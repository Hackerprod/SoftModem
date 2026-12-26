/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Host fixture with a deterministic 240 MHz cycle counter. */
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <math.h>

enum { phases=12, us=240, ms=us*1000, frame_cycles=10*ms };
struct group { uint64_t origin; int pci; double sum; int count; };
static uint64_t now_cycles;
static uint64_t sdr_cycles64(void) { return now_cycles; }
#include "anchor.h"

static void sample(int index,uint64_t t,float hz,int pci)
{
    anchors[index].boundary=t;
    anchors[index].hz=hz;
    anchors[index].pci=pci;
}

int main(void)
{
    struct group g={0};
    const uint64_t base=UINT64_C(5000000000);
    assert(t_boundary(base,16)==base+us-104000+5*ms);
    now_cycles=base+frame_cycles;
    sample(0,base,100,42);
    assert(!anchor_choose(&g,1,0));
    sample(1,base+us,100,42);
    assert(!anchor_choose(&g,2,0));
    sample(1,now_cycles,100,43);
    assert(!anchor_choose(&g,2,0));

    /* Both bounds are strict, including negative residuals and offsets. */
    for (int sign=-1;sign<=1;sign+=2) {
        sample(1,now_cycles,(float)(100+sign*7000),42);
        assert(!anchor_choose(&g,2,0));
        sample(1,(uint64_t)((int64_t)now_cycles+sign*2*us),100,42);
        assert(!anchor_choose(&g,2,0));
        sample(1,(uint64_t)((int64_t)now_cycles+sign*(2*us-1)),(float)(100+sign*6999),42);
        assert(anchor_choose(&g,2,0));
        assert(g.origin>now_cycles && g.count==1 && g.pci==42);
    }

    /* Prefer the two newest observations. An isolated PCI is harmless
     * until a second internally consistent but incompatible pair appears. */
    sample(1,base+frame_cycles,200,42);
    sample(2,base+2*frame_cycles,400,42);
    sample(3,base+3*frame_cycles,100,43);
    sample(4,base+4*frame_cycles,100,43);
    now_cycles=base+5*frame_cycles;
    assert(anchor_choose(&g,4,0));
    assert(g.sum==300 && g.origin==now_cycles+frame_cycles);
    assert(!anchor_choose(&g,5,0));
    sample(3,base+3*frame_cycles+10*us,100,42);
    sample(4,base+4*frame_cycles+10*us,100,42);
    assert(!anchor_choose(&g,5,0));

    /* At 10000 ppb each frame changes by exactly 24 cycles. Over a
     * hundred frames the wrong seed fails the two microsecond bound. */
    for (int sign=-1;sign<=1;sign+=2) {
        uint64_t period=(uint64_t)(frame_cycles+sign*24);
        sample(1,base+100*period,300,42);
        now_cycles=base+103*period+us;
        assert(!anchor_choose(&g,2,0));
        assert(!anchor_choose(&g,2,-sign*10000));
        assert(anchor_choose(&g,2,sign*10000));
        assert(g.origin==base+104*period && g.sum==200);
    }
    puts("PASS SF5 anchor timing, ambiguity, thresholds, PCI and seeded drift");
    return 0;
}
