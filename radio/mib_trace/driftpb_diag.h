/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once
#include <limits.h>
#include <stdbool.h>

/* Single receiver task. Only aggregate values cross the decoder boundary. */
struct pbch_diag {
    int a, b, e, g, r, f;
    int h2, h3, e2f, e3f, r02, r13;
    unsigned fstd, deg, degf, port;
};
extern bool pbch_fixed;
extern struct pbch_diag pbch_probe;

/* Distinguish absent measurements from valid zero correlations. */
static inline struct pbch_diag pbch_empty(void)
{
    return (struct pbch_diag){.a=-1, .b=-1, .e=INT_MIN, .g=INT_MIN, .r=-1, .f=-1,
        .h2=-1, .h3=-1, .e2f=INT_MIN, .e3f=INT_MIN, .r02=-1, .r13=-1};
}
