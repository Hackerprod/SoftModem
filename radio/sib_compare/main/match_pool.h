/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* PR21 cs_identify classes. Keep one provisional pool until a strong match. */
#pragma once
#include <math.h>
#include <string.h>
#include "cell_search.h"

enum { phases = 12, max_rounds = 6 };
struct group {
    int pci, count;
    float sum;
    uint64_t origin;
};
struct match_pool {
    int strong, weak, used, best;
    struct group groups[phases * max_rounds];
};
struct burst_pick {
    int sure;
    struct cs_ident id;
};

/* Filter before ranking. Only compare metrics within one confidence class. */
static inline void consider_root(struct burst_pick *pick, int sure, const struct cs_ident *id)
{
    if ((sure != 1 && sure != 2) || id->sss.layout != CS_FDD_NORMAL ||
        !(id->pss.metric >= CS_PSS_MIN && fabsf(id->pss.cfo_hz) <= 50000 &&
          id->sss.metric > 0 && isfinite(id->sss.metric))) return;
    if (sure > pick->sure || (sure == pick->sure && id->sss.metric > pick->id.sss.metric)) {
        pick->sure = sure;
        pick->id = *id;
    }
}

/* Count weak only captures even after a strong result but never mix their
 * timing or carrier estimates with strong evidence even for the same PCI. */
static inline void record_pick(struct match_pool *pool, const struct burst_pick *pick, uint64_t origin)
{
    if (!pick->sure) return;
    if (pick->sure == 1) {
        pool->weak++;
        if (pool->strong) return;
    } else {
        if (!pool->strong) {
            memset(pool->groups, 0, sizeof(pool->groups));
            pool->used = pool->best = 0;
        }
        pool->strong++;
    }
    /* One insertion at most per scheduled burst. */
    int i = 0;
    while (i < pool->used && pool->groups[i].pci != pick->id.pci) i++;
    if (i == pool->used) pool->groups[pool->used++].pci = pick->id.pci;
    struct group *g = &pool->groups[i];
    g->sum += pick->id.pss.cfo_hz;
    g->origin = origin;
    g->count++;
    if (g->count >= pool->groups[pool->best].count) pool->best = i;
}
