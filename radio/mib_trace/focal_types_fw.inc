/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Un solo observador, activo exclusivamente durante la primaria de SF5. */
enum {
    FOCAL_ARMED = 1, FOCAL_SI, FOCAL_SYMBOL, FOCAL_GRID, FOCAL_READ, FOCAL_DONE, FOCAL_BAD,
    FOCAL_TIE = 4, FOCAL_VALID = 8, FOCAL_BYTES = 5
};
struct focal_observer {
    uint8_t state, value[FOCAL_BYTES];
};
extern struct focal_observer focal_attempt;
