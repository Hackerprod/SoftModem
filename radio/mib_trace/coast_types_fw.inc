/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* La misma posicion de memoria pasa de GAIN a C1 tras validar ambas rutas. */
enum {
    COAST_FIRST = 1U, COAST_IDENTITY = 2U, COAST_PREFIX = 4U, COAST_APPLIED = 8U,
    COAST_COMPARE = 16U, COAST_SAME = 32U, COAST_ERROR = 64U, COAST_UPER = 128U,
    COAST_LAST = ((burst_n - 1) * 24) / 25 - (15360 - 1)
};
struct coast_row {
    uint16_t start, k, t01, t23, t11, d0, d1, d11, clip_a, clip_b;
    uint8_t rb, nr, cfi, rv, phase, mask_a, mask_b, flags;
};
_Static_assert(COAST_LAST == 364 && sizeof(struct coast_row) == 28 &&
               sizeof(struct coast_row) == sizeof(struct gain_row) &&
               offsetof(struct coast_row, rb) == 20 &&
               _Alignof(struct gain_row) % _Alignof(struct coast_row) == 0,
               "COAST ventana y memoria");

/* El orden varia por posicion pero nunca selecciona la ponderacion. */
static bool coast_first(int i, int inv)
{
    if (i < ANCHOR_CAL || i >= PHASE_CAPACITY || (unsigned)inv > 1) return false;
    const unsigned t = i - ANCHOR_CAL, j = t / 2;
    return ((j % 4 == 1 || j % 4 == 2) ^ inv ^ (t & 1U)) != 0;
}

static unsigned gain_plan(int i, int inv)
{
    return i >= ANCHOR_CAL && i < PHASE_CAPACITY && (unsigned)inv <= 1 ? GAIN_PLAN : 0;
}
