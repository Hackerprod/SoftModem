/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* La mascara temporal distingue una medida nula de una medida ausente. */
enum {
    AG_01A, AG_01B, AG_23A, AG_23B, AG_11A, AG_11B, AG_PAIRS,
    AG_COMPLETE = (1U << AG_PAIRS) - 1, AG_ERROR = 1U << AG_PAIRS
};
struct angle_row {
    int16_t pq[2 * AG_PAIRS];
    uint16_t mask;
};
_Static_assert(AG_PAIRS == 6 && sizeof(struct angle_row) == 26, "ANGLE layout");
struct angle_row *angle_current(void);
