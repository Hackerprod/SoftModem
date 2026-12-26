/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once

/* Only the serial RX worker accesses these selected SF5 observations. */
enum { ANCHOR_ROUNDS=6, ANCHOR_CAPACITY=phases*ANCHOR_ROUNDS };
typedef struct { uint64_t boundary; float hz; int pci; } anchor_t;
static anchor_t anchors[ANCHOR_CAPACITY];

static uint64_t t_boundary(uint64_t t,int pos)
{
    return t+(uint64_t)pos*(us/16)-104000U+5*ms;
}

/* A match needs a positive integer frame separation on the seeded clock. */
static bool anchor_match(int i,int j,double period,double *residual)
{
    const anchor_t *a=&anchors[i], *b=&anchors[j];
    if (a->pci!=b->pci || fabs((double)b->hz-a->hz)>=7000 || b->boundary<=a->boundary)
        return false;
    uint64_t delta=b->boundary-a->boundary;
    long long n=llround((double)delta/frame_cycles);
    *residual=(double)delta-n*period;
    return n>0 && fabs(*residual)<2*us;
}

/* Prefer the latest pair. All observations participating in qualifying pairs
 * must agree with each other. Isolated observations cannot create a tie. */
static bool anchor_choose(struct group *g,int count,int ppb)
{
    bool member[ANCHOR_CAPACITY]={0};
    double period=frame_cycles*(1.0+ppb*1e-9);
    double residual=0, selected=0;
    int first=-1, last=-1;
    for (int j=1;j<count;j++) for (int i=0;i<j;i++) {
        if (!anchor_match(i,j,period,&residual)) continue;
        member[i]=member[j]=true;
        first=i;
        last=j;
        selected=residual;
    }
    if (last<0) return false;
    for (int j=1;j<count;j++) if (member[j]) {
        for (int i=0;i<j;i++)
            if (member[i] && !anchor_match(i,j,period,&residual)) return false;
    }

    /* Project once before initializing the adaptive clock at the new origin. */
    const anchor_t *a=&anchors[first], *b=&anchors[last];
    uint64_t now=sdr_cycles64();
    uint64_t steps=now<b->boundary?0:(uint64_t)floor((now-b->boundary)/period)+1;
    g->origin=b->boundary+(uint64_t)llround(steps*period);
    if (g->origin<=now) g->origin=b->boundary+(uint64_t)llround((steps+1)*period);
    g->pci=b->pci;
    g->sum=((double)a->hz+b->hz)*0.5;
    g->count=1;
    printf("ANCHOR hypothesis=sf5_pair pci=%d delta_hz=%.9f residual_us=%.9f\n",
           b->pci,(double)b->hz-a->hz,selected/us);
    return true;
}
