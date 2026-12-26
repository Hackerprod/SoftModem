/* SPDX-License-Identifier: AGPL-3.0-or-later */
#ifndef SSS_DIAG_H_
#define SSS_DIAG_H_

#include "cell_search.h"

/* Keep identities and raw symbols off the serial link. Scores use millionths. */
struct sss_summary {
    int max, sec, exp;
    uint8_t rank, flags, mask;
};

struct sss_row {
    int ps, eq, dt;
    struct sss_summary arm[4];
};

/* Compare the original, normalized, permuted and nominal arms without reselection. */
void sss_compare(const float *x, int n, const struct pss_cand *p, int expected_group,
                 int nominal_pos, const struct sss_hit *original, struct sss_row *row);

#endif
