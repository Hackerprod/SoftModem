/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once
#include <limits.h>

/* Single receiver task. Only aggregate values cross the decoder boundary. */
struct pbch_diag {
    int a, b, e, g, r, f;
    unsigned fstd, deg, degf, port;
};
extern struct pbch_diag pbch_probe;

/* Distinguish absent measurements from valid zero correlations. */
static inline struct pbch_diag pbch_empty(void)
{
    return (struct pbch_diag){.a=-1, .b=-1, .e=INT_MIN, .g=INT_MIN, .r=-1, .f=-1};
}
