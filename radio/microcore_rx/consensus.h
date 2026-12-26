/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once

#ifdef ESP_PLATFORM
#include <errno.h>
#include "esp_heap_caps.h"
#endif

static int slope_compare(const void *x,const void *y)
{
    double a=*(const double *)x, b=*(const double *)y;
    return (a>b)-(a<b);
}

/* Freeze the sweep in capture order. The final two observations contribute
 * only to validation. A degenerate training pair invalidates the entire fit. */
static bool consensus_fit(int count,int *seed,double *consensus_slopes)
{
    int used=0;
    for (int j=1;j<count-2;j++) for (int i=0;i<j;i++) {
        if (anchors[j].boundary<=anchors[i].boundary) return false;
        uint64_t delta=anchors[j].boundary-anchors[i].boundary;
        long long n=llround((double)delta/frame_cycles);
        if (n<=0) return false;
        double nominal=n*(double)frame_cycles;
        consensus_slopes[used++]=1e9*((double)delta-nominal)/nominal;
    }
    qsort(consensus_slopes,used,sizeof(consensus_slopes[0]),slope_compare);
    double median=consensus_slopes[used/2];
    if (!(used&1)) median=(median+consensus_slopes[used/2-1])*0.5;
    long long fitted=llround(median);
    if (fitted < -30000 || fitted > 30000) return false;

    /* Validate every edge, including both held out points and cross pairs.
     * Never trim candidates, change the seed or retry after a failed check. */
    double period=frame_cycles*(1.0+fitted*1e-9), residual;
    bool valid=true;
    for (int j=1;j<count;j++) for (int i=0;i<j;i++)
        if (!anchor_match(i,j,period,&residual)) valid=false;
    if (!valid) return false;
    *seed=(int)fitted;
    return true;
}

/* Return one for a valid fit, zero for a rejected sweep and a negative
 * error for allocation failure. Release PSRAM before projecting the anchor. */
static int consensus_seed(int count,int *seed)
{
    if (count<5 || count>ANCHOR_CAPACITY) return 0;
#ifdef ESP_PLATFORM
    size_t pairs=(size_t)(count-2)*(count-3)/2;
    double *slopes=heap_caps_malloc(pairs*sizeof(*slopes),MALLOC_CAP_SPIRAM|MALLOC_CAP_8BIT);
    if (!slopes) return -ENOMEM;
    bool valid=consensus_fit(count,seed,slopes);
    heap_caps_free(slopes);
    return valid;
#else
    enum { FIT_MAX=ANCHOR_CAPACITY-2 };
    static double slopes[FIT_MAX*(FIT_MAX-1)/2];
    return consensus_fit(count,seed,slopes);
#endif
}
