/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Synthetic 240 MHz observations exercise the actual anchor and clock fit. */
#include <assert.h>
#include <stdio.h>
#include <stdbool.h>
#include <stdint.h>
#include "match_pool.h"
enum { us=240,ms=240000,frame_cycles=2400000 };
#include "anchor.h"
#include "consensus.h"
int main(void) {
    struct group g={0};
    int fit=0;
    assert(ANCHOR_CAPACITY==72 && !anchor_choose(&g,0,-9100));
    assert(t_boundary(104000,0)==5*ms);
    for(int i=0;i<72;i++)
        anchors[i]=(anchor_t){5000000000ULL+(uint64_t)i*239997816ULL, 500.0f, 7};
    assert(anchor_choose(&g,72,-9100) && g.origin==anchors[71].boundary);
    assert(!anchor_choose(&g,72,0));
    assert(consensus_seed(4,&fit)==0);
    assert(consensus_seed(72,&fit)==1 && fit==-9100);
    anchors[71].boundary+=2*us;
    assert(consensus_seed(72,&fit)==0);
    anchors[1].pci=8;
    assert(!anchor_choose(&g,2,-9100));
    anchors[1].pci=7;
    anchors[1].hz+=7000;
    assert(!anchor_choose(&g,2,-9100));
    simulate_oom=1;
    assert(consensus_seed(6,&fit)==-ENOMEM);
    puts("PASS synthetic clock, bounds, held-out disagreement and memory failure");
}
