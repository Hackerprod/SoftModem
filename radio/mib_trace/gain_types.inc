/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* El plan se fija antes de la captura. Los demas bits requieren una medida real. */
enum {
    GAIN_PLAN = 1U, GAIN_PRESENT = 2U, GAIN_APPLIED = 4U, GAIN_ERROR = 8U,
    GAIN_DEFINED = 16U, GAIN_CLIP_U = 32U, GAIN_CLIP_W = 64U, GAIN_NEW = 128U,
    GAIN_NULL = 256U, GAIN_MASK = 511U
};
struct gain_row {
    uint16_t flags, zero_u, clip_u, zero_w, clip_w, added, concentration;
    int16_t projection;
    float initial, final, ratio;
};
_Static_assert(sizeof(float) == 4 && sizeof(struct gain_row) == 28, "GAIN layout");
struct gain_row *gain_current(void);
bool gain_calibration(unsigned clipped);
