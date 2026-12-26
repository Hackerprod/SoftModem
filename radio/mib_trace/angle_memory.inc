/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <stddef.h>
/* La fila de calculo sigue siendo de trece enteros. Solo se estrecha al guardarla. */
struct quality_saved {
    int16_t rb, nr, cfi, k, n0, n1, d0, d1, f01, f23, t01, angle, invalid;
};
struct angle_tracking {
    int angle, invalid;
};
static struct quality_saved *quality_rows;
static struct anchor_sweep {
    struct epoch_counts epoch[PHASE_CAPACITY];
    struct smooth_row smooth[PHASE_CAPACITY];
    struct quality_saved rows[PHASE_CAPACITY];
    struct angle_row angles[PHASE_CAPACITY - ANCHOR_CAL];
    struct quality_row work;
    uint8_t b[PHASE_CAPACITY];
    int16_t hz[PHASE_CAPACITY];
    int n, delta;
    uint8_t valid_mask, transport_error;
} *anchor_run;
_Static_assert(sizeof(struct quality_row) == 52 && sizeof(struct quality_saved) == 26 &&
               sizeof(struct angle_tracking) <= offsetof(struct quality_saved, invalid) &&
               sizeof(struct anchor_sweep) == 7968, "ANGLE table sizes");
_Static_assert(_Alignof(float) % _Alignof(struct quality_saved) == 0 &&
               _Alignof(float) % _Alignof(struct angle_row) == 0 &&
               offsetof(struct anchor_sweep, rows) % _Alignof(struct quality_saved) == 0 &&
               offsetof(struct anchor_sweep, angles) % _Alignof(struct angle_row) == 0 &&
               offsetof(struct anchor_sweep, work) % _Alignof(struct quality_row) == 0,
               "ANGLE table alignment");

/* Prestar la fila solo durante la inspeccion de difusion posterior al ajuste. */
struct angle_row *angle_current(void)
{
    if (!anchor_run || quality_current != &anchor_run->work ||
        phase_count <= ANCHOR_CAL || phase_count > PHASE_CAPACITY) return NULL;
    return &anchor_run->angles[phase_count - 1 - ANCHOR_CAL];
}

/* Un fallo de transporte nunca cambia la pareja de enteros que consume FOLLOW. */
static struct angle_tracking angle_tracking_read(const struct quality_saved *row)
{
    struct angle_tracking f = {row->angle, row->invalid};
    if (row->invalid == -1) memcpy(&f, row, sizeof f);
    return f;
}

/* No guardar una parte de una fila desbordada. El marcador negativo veta Y1.
 * Los primeros octetos de esa fila quedan solo para los dos enteros de FOLLOW. */
static bool angle_save(struct quality_saved *dst, const struct quality_row *q, bool grant)
{
    const int input[] = {q->rb, q->nr, q->cfi, q->k, q->n0, q->n1, q->d0, q->d1,
                         q->f01, q->f23, q->t01, q->angle, q->invalid};
    int16_t saved[sizeof input / sizeof *input];
    _Static_assert(sizeof saved == sizeof *dst, "ANGLE quality fields");
    bool ok = (unsigned)q->invalid <= 1;
    for (unsigned j = 0; j < sizeof input / sizeof *input; j++)
        if (input[j] < INT16_MIN || input[j] > INT16_MAX) ok = false;
    if (!ok) {
        struct angle_tracking f = {q->angle, q->invalid};
        *dst = (struct quality_saved){0};
        memcpy(dst, &f, sizeof f);
        dst->invalid = -1;
        return false;
    }
    if (!grant) {
        *dst = (struct quality_saved){0};
    } else {
        for (unsigned j = 0; j < sizeof input / sizeof *input; j++)
            saved[j] = (int16_t)input[j];
        memcpy(dst, saved, sizeof saved);
    }
    return true;
}

/* La reserva de la fila compartida termina antes de publicar el resultado. */
static void angle_begin(void)
{
    quality_current = NULL;
    if (anchor_run && quality_rows) {
        discard(&anchor_run->work, sizeof anchor_run->work);
        quality_current = &anchor_run->work;
    }
}

/* Una observacion requiere las seis correlaciones aun si despues falla el CRC. */
static void angle_finish(int i, bool grant)
{
    struct quality_row *q = &anchor_run->work;
    if (grant && !q->nr) q->invalid = 1;
    if (!angle_save(&quality_rows[i], q, grant)) anchor_run->transport_error = 1;
    discard(q, sizeof *q);
    if (i < ANCHOR_CAL) return;
    struct angle_row *row = &anchor_run->angles[i - ANCHOR_CAL];
    if (row->mask != (grant ? AG_COMPLETE : 0)) {
        discard(row, sizeof *row);
        row->mask = AG_ERROR;
    }
}
