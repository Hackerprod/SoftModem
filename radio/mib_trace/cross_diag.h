/* SPDX-License-Identifier: AGPL-3.0-or-later */
#ifndef CROSS_DIAG_H_
#define CROSS_DIAG_H_

#include "cell_search.h"

/* Keep identities and raw symbols off the serial link. Scores use millionths. */
struct sss_summary {
    int max, sec, exp;
    uint8_t rank, flags, mask, rival;
};

/* Each pair uses raw then normalized. Only the first also has a permutation. */
enum { cross_peak = 0, cross_nominal = 3, cross_base_peak = 5, cross_base_nominal = 7, cross_count = 9 };
#define CROSS_LABELS "anptubcde"
_Static_assert(sizeof(CROSS_LABELS) == cross_count + 1, "Arm label count mismatch");

struct sss_row {
    int ps, eq, dt, dcfo;
    struct sss_summary arm[cross_count];
};

/* Compare the original, normalized, permuted and nominal arms without reselection. */
void sss_compare(const float *x, int n, const struct pss_cand *p, int expected_group,
                 int nominal_pos, float base_hz, const struct sss_hit *original, struct sss_row *row);

#endif
