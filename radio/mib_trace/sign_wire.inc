/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include "esp_rom_crc.h"

/* E1 aporta 80 bytes sin CRC. SIGN agrega 15 palabras y un unico CRC final. */
enum {
    S1_BODY = 80 + 15 * 2, S1_BYTES = S1_BODY + 4,
    S1_CHARS = S1_BYTES / 3 * 4
};
_Static_assert(CHAR_BIT == 8 && sizeof(int) == 4 && PHASE_CAPACITY <= UINT16_MAX,
               "Unexpected S1 integer widths");
_Static_assert(S1_BYTES == 114 && S1_BYTES % 3 == 0 && S1_CHARS == 152,
               "Unexpected S1 wire size");

/* Extraer solo los bytes bajos conserva el signo del campo en complemento a dos. */
static void s1_le(uint8_t *dst, uint64_t value, unsigned width)
{
    for (unsigned k = 0; k < width; k++) {
        dst[k] = (uint8_t)value;
        value >>= 8;
    }
}

/* Enumerar cada campo evita transmitir relleno, punteros o datos de las muestras. */
static bool s1_pack(uint8_t out[S1_BYTES], int i, unsigned round)
{
    const struct phase_row *p = &phase_rows[i];
    const struct join_result *j = &join_rows[i];
    const struct quality_row *q = &quality_rows[i];
    const struct smooth_row *m = &anchor_run->smooth[i];
    const struct late_row *l = &late_rows[i];
    const struct sign_counts *s = &anchor_run->sign[i];
    const int n = i < ANCHOR_CAL ? 0 : anchor_run->n;
    const int delta = i < ANCHOR_CAL ? 0 : anchor_run->delta;
    const int qual[] = {q->rb, q->nr, q->cfi, q->k, q->n0, q->n1, q->d0, q->d1,
                        q->f01, q->f23, q->t01, q->angle, q->invalid};
    const uint16_t words[] = {
        m->b, m->applied, m->err, m->n0, m->n1, m->d0, m->d1, m->t01, m->interior, m->zero,
        l->flags, l->n4, l->n8, l->n23, l->t23a, l->t23b, l->d8a, l->d8b, l->dra, l->drb,
        s->n, s->z, s->both, s->add, s->fix
    };
    _Static_assert(29 + 2 * (sizeof qual / sizeof *qual) == 55 && 60 + sizeof words == S1_BODY,
                   "Unexpected S1 field count");

    /* Comprobar los estrechamientos. Una medicion fallida conserva sus indicadores. */
    if ((p->arm | p->ok | p->work | p->lock | p->grant | p->crc | p->uper | p->veto |
         j->mix | j->used | j->trust | j->accepted | anchor_run->b[i]) > 1 ||
        (m->b | m->applied | m->err) > 1 || (unsigned)q->invalid > 1 ||
        l->flags > 31 || n < 0 || n > ANCHOR_CAL ||
        delta < INT16_MIN || delta > INT16_MAX) return false;
    out[0] = round ? 129 : 1;
    s1_le(out + 1, i, 2);
    out[3] = p->arm | (p->ok << 1) | (p->work << 2) | (p->lock << 3) |
             (p->grant << 4) | (p->crc << 5) | (p->uper << 6) | (p->veto << 7);
    s1_le(out + 4, p->step, 4);
    out[8] = (uint8_t)p->phase;
    out[9] = (uint8_t)p->rv;
    s1_le(out + 10, p->offset, 8);
    s1_le(out + 18, p->cp, 2);
    s1_le(out + 20, p->dt, 8);
    out[28] = j->mix | (j->used << 1) | (j->trust << 2) | (j->accepted << 3) |
              (anchor_run->b[i] << 4);
    for (unsigned k = 0; k < sizeof qual / sizeof *qual; k++) {
        if (qual[k] < INT16_MIN || qual[k] > INT16_MAX) return false;
        s1_le(out + 29 + 2 * k, qual[k], 2);
    }
    s1_le(out + 55, anchor_run->hz[i], 2);
    out[57] = (uint8_t)n;
    s1_le(out + 58, delta, 2);
    for (unsigned k = 0; k < sizeof words / sizeof *words; k++)
        s1_le(out + 60 + 2 * k, words[k], 2);
    s1_le(out + S1_BODY, esp_rom_crc32_le(0, out, S1_BODY), 4);
    return true;
}

/* Cada grupo tiene tres bytes completos. La salida canonica nunca lleva relleno. */
static bool s1_emit(int i, unsigned round)
{
    static const char alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    uint8_t packet[S1_BYTES];
    char line[S1_CHARS + 1];
    bool ok = s1_pack(packet, i, round);
    if (ok) {
        for (unsigned src = 0, dst = 0; src < S1_BYTES; src += 3) {
            unsigned v = (packet[src] << 16) | (packet[src + 1] << 8) | packet[src + 2];
            line[dst++] = alphabet[v >> 18];
            line[dst++] = alphabet[(v >> 12) & 63];
            line[dst++] = alphabet[(v >> 6) & 63];
            line[dst++] = alphabet[v & 63];
        }
        line[S1_CHARS] = 0;
        ok = printf("S1 %s\n", line) == S1_CHARS + 4;
    }
    discard(packet, sizeof packet);
    discard(line, sizeof line);
    return ok;
}

/* Solo al final del barrido. Mantener todos los indices aun ante fallos de salida. */
static void sign_report(void)
{
    unsigned errors = 0;
    if (phase_count < 0 || phase_count > PHASE_CAPACITY ||
        (phase_count && (!phase_rows || !anchor_run || !late_rows ||
                         quality_rows != anchor_run->rows))) {
        errors++;
    } else {
        for (unsigned round = 0; round < 2; round++)
            for (int i = 0; i < phase_count; i++)
                if (!s1_emit(i, round)) errors++;
    }
    printf("S1END count=%d err=%u\n", phase_count, errors);
    if (late_rows) discard(late_rows, LATE_BYTES);
    if (anchor_run) discard(anchor_run, QUALITY_BYTES);
    if (phase_rows) discard(phase_rows, PHASE_CAPACITY * sizeof *phase_rows);
    discard(join_rows, sizeof join_rows);
    late_rows = NULL;
    anchor_run = NULL;
    quality_rows = NULL;
    phase_count = 0;
}
