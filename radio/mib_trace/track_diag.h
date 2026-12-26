/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once
#include "cell_search.h"

/* Compare raw and normalized rankings at the same refined primary peak. */
void track_detect(const float *x, int n, const struct pss_cand *p, struct sss_hit hits[2]);
