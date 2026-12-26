/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Confirm only independent PBCH observations from one fixed tune and frame grid. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <esp_sdr/dl_decode.h>

struct observation {
    uint64_t frame;
    struct esp_sdr_mib mib;
};

/* Reserved bandwidth codes and impossible field values cannot confirm a result. */
static inline bool usable(const struct esp_sdr_mib *m)
{
    return m->ok && (m->nprb == 6 || m->nprb == 15 || m->nprb == 25 ||
                     m->nprb == 50 || m->nprb == 75 || m->nprb == 100) &&
           (m->ports == 1 || m->ports == 2 || m->ports == 4) &&
           (unsigned)m->phich_ext < 2 && (unsigned)m->phich_res < 4 && (unsigned)m->sfn < 1024;
}

/* Count skipped frames as well as decoded frames, including SFN rollover. */
static inline bool coherent(const struct observation *a, const struct observation *b)
{
    const struct esp_sdr_mib *x = &a->mib, *y = &b->mib;
    return b->frame > a->frame && usable(x) && usable(y) &&
           x->nprb == y->nprb && x->ports == y->ports &&
           x->phich_ext == y->phich_ext && x->phich_res == y->phich_res &&
           (x->sfn + b->frame - a->frame) % 1024 == (unsigned)y->sfn;
}
