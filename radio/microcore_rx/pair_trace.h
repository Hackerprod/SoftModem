/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once

/* Two attempts per reference, two references per five seconds, one minute. */
enum { TRACE_REFS=2*2*(60/5) };
typedef struct {
    uint64_t dt;
    double observed, prediction, innovation;
    int sec, attempt, quality;
} trace_ref_t;

static struct {
    bool enabled;
    int ppb, count, first, last, used;
    int burst[ANCHOR_CAPACITY];
    uint64_t now, origin;
    const char *state;
    trace_ref_t refs[TRACE_REFS];
} pair_trace;

/* Reset before tuning so failed attempts cannot reuse a previous decision. */
static void trace_begin(bool enabled,int ppb)
{
    if (!enabled) return;
    memset(&pair_trace,0,sizeof(pair_trace));
    pair_trace.enabled=true;
    pair_trace.ppb=ppb;
    pair_trace.first=pair_trace.last=-1;
    pair_trace.state="incomplete";
}

/* Reuse the original selected candidates. No extra timer reads or serial
 * writes are needed during the acquisition and reference schedules. */
static void trace_dump(void)
{
    if (!pair_trace.enabled) return;
    pair_trace.enabled=false;
    for (int i=0;i<pair_trace.count;i++) {
        const anchor_t *a=&anchors[i];
        printf("CAND idx=%d burst=%d boundary=%llu pci=%d hz=%.9g\n",
               i,pair_trace.burst[i],(unsigned long long)a->boundary,a->pci,(double)a->hz);
    }
    printf("CHOICE count=%d ppb=%d us=%d frame_cycles=%d state=%s first=%d last=%d now=%llu origin=%llu\n",
           pair_trace.count,pair_trace.ppb,us,frame_cycles,pair_trace.state,
           pair_trace.first,pair_trace.last,(unsigned long long)pair_trace.now,
           (unsigned long long)pair_trace.origin);
    for (int i=0;i<pair_trace.used;i++) {
        const trace_ref_t *r=&pair_trace.refs[i];
        printf("INNOV sec=%d try=%d quality=%d dt=%llu observed=%.17g prediction=%.17g innovation=%.17g\n",
               r->sec,r->attempt,r->quality,(unsigned long long)r->dt,
               r->observed,r->prediction,r->innovation);
    }
}
