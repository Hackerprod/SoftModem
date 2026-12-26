/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Synthetic classifier outcomes exercise selection without a radio. */
#include <assert.h>
#include <stdio.h>
#include "../main/match_pool.h"

static struct cs_ident sample(int pci, float metric, float offset)
{
    struct cs_ident id = {0};
    id.pci = pci;
    id.sss.layout = CS_FDD_NORMAL;
    id.sss.metric = metric;
    id.pss.metric = CS_PSS_MIN;
    id.pss.cfo_hz = offset;
    return id;
}

int main(void)
{
    struct cs_ident strong = sample(4, 0.5f, -7);
    struct cs_ident weak = sample(4, 0.3f, 19);
    struct cs_ident other = sample(9, 0.25f, 12);
    struct cs_ident higher = sample(8, 0.8f, 33);
    struct burst_pick pick = {0};
    struct match_pool pool = {0};

    /* Artificially invert scores to check that confidence wins both ways. */
    for (int first = 0; first < 2; first++) {
        pick = (struct burst_pick){0};
        if (first) consider_root(&pick, 2, &strong);
        consider_root(&pick, 1, &higher);
        if (!first) consider_root(&pick, 2, &strong);
        assert(pick.sure == 2 && pick.id.pci == 4);
        consider_root(&pick, 2, &higher);
        assert(pick.id.pci == 8);
    }
    /* Weak only history across two groups with a nonzero winner index. */
    pick = (struct burst_pick){0};
    consider_root(&pick, 1, &other);
    record_pick(&pool, &pick, 1);
    consider_root(&pick, 1, &weak);
    record_pick(&pool, &pick, 2);
    record_pick(&pool, &pick, 3);
    assert(pool.weak == 3 && pool.strong == 0 && pool.best == 1 && pool.used == 2);
    assert(pool.groups[1].count == 2 && pool.groups[1].sum == 38 && pool.groups[1].origin == 3);

    /* Rejected strong roots must leave provisional observations intact. */
    struct cs_ident bad = higher;
    bad.pss.cfo_hz = 50001;
    consider_root(&pick, 2, &bad);
    bad = higher;
    bad.pss.metric = CS_PSS_MIN / 2;
    consider_root(&pick, 2, &bad);
    bad = higher;
    bad.sss.layout = CS_TDD_NORMAL;
    consider_root(&pick, 2, &bad);
    record_pick(&pool, &pick, 4);
    assert(pool.strong == 0 && pool.groups[1].count == 3);

    /* Same PCI as the provisional winner. Reset even the inactive slots. */
    consider_root(&pick, 2, &strong);
    record_pick(&pool, &pick, 5);
    assert(pool.weak == 4 && pool.strong == 1 && pool.used == 1 && pool.best == 0);
    assert(pool.groups[0].pci == 4 && pool.groups[0].count == 1);
    assert(pool.groups[0].sum == -7 && pool.groups[0].origin == 5);
    assert(!pool.groups[1].count && !pool.groups[1].pci && !pool.groups[1].origin && !pool.groups[1].sum);
    record_pick(&pool, &pick, 6);
    pick = (struct burst_pick){0};
    consider_root(&pick, 1, &weak);
    record_pick(&pool, &pick, 7);
    assert(pool.weak == 5 && pool.strong == 2 && pool.groups[0].count == 2);
    assert(pool.groups[0].sum == -14 && pool.groups[0].origin == 6);

    /* Empty selection and invalid layout cannot seed a pool. */
    pool = (struct match_pool){0};
    pick = (struct burst_pick){0};
    consider_root(&pick, 0, &strong);
    consider_root(&pick, 2, &bad);
    record_pick(&pool, &pick, 8);
    assert(!pool.weak && !pool.strong && !pool.used && !pool.groups[0].count);
    puts("PASS match pool");
    return 0;
}
