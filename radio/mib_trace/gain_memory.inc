/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Los campos originales de calidad y seguimiento se conservan en g_x1. */
static struct anchor_sweep {
    struct epoch_counts epoch[PHASE_CAPACITY];
    struct smooth_row smooth[PHASE_CAPACITY];
    struct quality_saved rows[PHASE_CAPACITY];
    struct gain_row gains[PHASE_CAPACITY - ANCHOR_CAL];
    uint16_t clips[ANCHOR_CAL];
    struct quality_row work;
    uint8_t b[PHASE_CAPACITY];
    int16_t hz[PHASE_CAPACITY];
    int n, delta;
    uint8_t valid_mask, transport_error;
} *anchor_run;
_Static_assert(sizeof(struct quality_row) == 52 && sizeof(struct quality_saved) == 26 &&
               sizeof(struct angle_tracking) <= offsetof(struct quality_saved, invalid) &&
               sizeof(struct anchor_sweep) == 8176 && sizeof anchor_run->clips == 16 &&
               sizeof anchor_run->gains == 96 * 28, "GAIN table sizes");
_Static_assert(_Alignof(float) % _Alignof(struct quality_saved) == 0 &&
               _Alignof(float) % _Alignof(struct gain_row) == 0 &&
               offsetof(struct anchor_sweep, rows) % _Alignof(struct quality_saved) == 0 &&
               offsetof(struct anchor_sweep, gains) % _Alignof(struct gain_row) == 0 &&
               offsetof(struct anchor_sweep, clips) % _Alignof(uint16_t) == 0 &&
               offsetof(struct anchor_sweep, work) % _Alignof(struct quality_row) == 0,
               "GAIN table alignment");

/* Las dos posiciones de cada pareja comparten brazo aun si la primera falta. */
static unsigned gain_plan(int i, int inv)
{
    unsigned j = (unsigned)(i - ANCHOR_CAL) / 2;
    return (((j & 3U) == 1 || (j & 3U) == 2) ^ inv) ? GAIN_PLAN : 0;
}

/* Prestar solo la fila de la inspeccion de difusion actualmente activa. */
struct gain_row *gain_current(void)
{
    if (!anchor_run || quality_current != &anchor_run->work ||
        phase_count <= ANCHOR_CAL || phase_count > PHASE_CAPACITY) return NULL;
    return &anchor_run->gains[phase_count - 1 - ANCHOR_CAL];
}

/* En calibracion la unica medida nueva procede directamente de GAP. */
bool gain_calibration(unsigned clipped)
{
    if (!anchor_run || quality_current != &anchor_run->work ||
        phase_count <= 0 || phase_count > ANCHOR_CAL || clipped > UINT16_MAX) return false;
    anchor_run->clips[phase_count - 1] = (uint16_t)clipped;
    return true;
}
