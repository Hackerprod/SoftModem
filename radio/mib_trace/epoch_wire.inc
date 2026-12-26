/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include "esp_rom_crc.h"

/* EPOCH conserva los 80 bytes comunes de SIGN y agrega siete palabras y siete octetos. */
enum {
    X1_COUNTS = 80 + 7 * 2, X1_BODY = X1_COUNTS + 7, X1_BYTES = X1_BODY + 4,
    X1_CHARS = X1_BYTES / 3 * 4
};
_Static_assert(CHAR_BIT == 8 && sizeof(int) == 4 && PHASE_CAPACITY <= UINT16_MAX,
               "Unexpected X1 integer widths");
_Static_assert(X1_BYTES == 105 && X1_BYTES % 3 == 0 && X1_CHARS == 140,
               "Unexpected X1 wire size");

/* Extraer solo los bytes bajos conserva el signo del campo en complemento a dos. */
static void x1_le(uint8_t *dst, uint64_t value, unsigned width)
{
    for (unsigned k = 0; k < width; k++) {
        dst[k] = (uint8_t)value;
        value >>= 8;
    }
}

/* Enumerar cada campo evita transmitir relleno, punteros o datos de las muestras. */
static bool x1_pack(uint8_t out[X1_BYTES], int i, unsigned round)
{
    const struct phase_row *p = &phase_rows[i];
    const struct join_result *j = &join_rows[i];
    const struct quality_row *q = &quality_rows[i];
    const struct smooth_row *m = &anchor_run->smooth[i];
    const struct late_row *l = &late_rows[i];
    const struct epoch_counts *e = &anchor_run->epoch[i];
    const int n = i < ANCHOR_CAL ? 0 : anchor_run->n;
    const int delta = i < ANCHOR_CAL ? 0 : anchor_run->delta;
    const int qual[] = {q->rb, q->nr, q->cfi, q->k, q->n0, q->n1, q->d0, q->d1,
                        q->f01, q->f23, q->t01, q->angle, q->invalid};
    const uint16_t words[] = {
        m->b, m->applied, m->err, m->n0, m->n1, m->d0, m->d1, m->t01, m->interior, m->zero,
        l->t23a, l->t23b, l->t11p, l->t11b, l->d11a, l->d11p, l->d11b
    };
    const uint8_t counts[] = {
        l->flags, l->n4, l->n8, l->n23, e->n11, e->nheld11, e->tail16
    };
    _Static_assert(29 + 2 * (sizeof qual / sizeof *qual) == 55 &&
                   60 + sizeof words == X1_COUNTS && X1_COUNTS + sizeof counts == X1_BODY,
                   "Unexpected X1 field count");

    /* Comprobar los estrechamientos. Una medicion fallida conserva sus indicadores. */
    if ((p->arm | p->ok | p->work | p->lock | p->grant | p->crc | p->uper | p->veto |
         j->mix | j->used | j->trust | j->accepted | anchor_run->b[i]) > 1 ||
        (m->b | m->applied | m->err) > 1 || (unsigned)q->invalid > 1 ||
        l->flags > 63 || n < 0 || n > ANCHOR_CAL ||
        delta < INT16_MIN || delta > INT16_MAX) return false;
    out[0] = round ? 130 : 2;
    x1_le(out + 1, i, 2);
    out[3] = p->arm | (p->ok << 1) | (p->work << 2) | (p->lock << 3) |
             (p->grant << 4) | (p->crc << 5) | (p->uper << 6) | (p->veto << 7);
    x1_le(out + 4, p->step, 4);
    out[8] = (uint8_t)p->phase;
    out[9] = (uint8_t)p->rv;
    x1_le(out + 10, p->offset, 8);
    x1_le(out + 18, p->cp, 2);
    x1_le(out + 20, p->dt, 8);
    out[28] = j->mix | (j->used << 1) | (j->trust << 2) | (j->accepted << 3) |
              (anchor_run->b[i] << 4);
    for (unsigned k = 0; k < sizeof qual / sizeof *qual; k++) {
        if (qual[k] < INT16_MIN || qual[k] > INT16_MAX) return false;
        x1_le(out + 29 + 2 * k, qual[k], 2);
    }
    x1_le(out + 55, anchor_run->hz[i], 2);
    out[57] = (uint8_t)n;
    x1_le(out + 58, delta, 2);
    for (unsigned k = 0; k < sizeof words / sizeof *words; k++)
        x1_le(out + 60 + 2 * k, words[k], 2);
    memcpy(out + X1_COUNTS, counts, sizeof counts);
    x1_le(out + X1_BODY, esp_rom_crc32_le(0, out, X1_BODY), 4);
    return true;
}

/* Cada grupo tiene tres bytes completos. La salida canonica nunca lleva relleno. */
static bool x1_emit(int i, unsigned round)
{
    static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    uint8_t packet[X1_BYTES];
    char line[X1_CHARS + 1];
    bool ok = x1_pack(packet, i, round);
    if (ok) {
        for (unsigned src = 0, dst = 0; src < X1_BYTES; src += 3) {
            unsigned v = (packet[src] << 16) | (packet[src + 1] << 8) | packet[src + 2];
            line[dst++] = alphabet[v >> 18];
            line[dst++] = alphabet[(v >> 12) & 63];
            line[dst++] = alphabet[(v >> 6) & 63];
            line[dst++] = alphabet[v & 63];
        }
        line[X1_CHARS] = 0;
        ok = printf("X1 %s\n", line) == X1_CHARS + 4;
    }
    discard(packet, sizeof packet);
    discard(line, sizeof line);
    return ok;
}

/* Solo al final del barrido. Mantener todos los indices aun ante fallos de salida. */
static void epoch_report(void)
{
    unsigned errors = 0;
    if (phase_count < 0 || phase_count > PHASE_CAPACITY ||
        (phase_count && (!phase_rows || !anchor_run || !late_rows ||
                         quality_rows != anchor_run->rows))) {
        errors++;
    } else {
        for (unsigned round = 0; round < 2; round++)
            for (int i = 0; i < phase_count; i++)
                if (!x1_emit(i, round)) errors++;
    }
    printf("X1END count=%d err=%u\n", phase_count, errors);
    if (late_rows) discard(late_rows, LATE_BYTES);
    if (anchor_run) discard(anchor_run, QUALITY_BYTES);
    if (phase_rows) discard(phase_rows, PHASE_CAPACITY * sizeof *phase_rows);
    discard(join_rows, sizeof join_rows);
    late_rows = NULL;
    anchor_run = NULL;
    quality_rows = NULL;
    phase_count = 0;
}
