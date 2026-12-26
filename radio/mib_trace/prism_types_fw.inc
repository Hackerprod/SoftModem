/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Las seis unidades se leen y escriben como octetos little endian. */
enum {
    FOCAL_ARMED = 1, FOCAL_SI, FOCAL_SYMBOL, FOCAL_GRID, FOCAL_READ, FOCAL_DONE, FOCAL_BAD,
    FOCAL_TIE = 4, FOCAL_VALID = 8, FOCAL_BYTES = 5
};
enum { PRISM_ROW = 12, PRISM_MEASURE_BYTES = 6, PRISM_DIAG_CLOSE = 9 };
struct focal_observer {
    uint8_t state, value[FOCAL_BYTES], c_code, d_code, metrics_ready;
};
extern struct focal_observer focal_attempt;
