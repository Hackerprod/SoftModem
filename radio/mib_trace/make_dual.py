# SPDX-License-Identifier: AGPL-3.0-or-later
"""Paired or active dual-core public control checks with timestamp telemetry."""
from pathlib import Path
import sys
from make_gap import once
from make_dual_phy import transform

def app(s):
    s=once(s,'enum { BATCH_ONLY = 1 };','''static int paired;
#define BATCH_ONLY (!paired)
extern int dual_on;
extern unsigned dual_submit,dual_join,dual_busy,dual_stack;
static unsigned one_step,two_step,later,valid_dt,above,shortest,longest;
static uint64_t elapsed_dt;
static int worst_margin,best_margin;
static unsigned ready40;
''')
    s=once(s,'    plan=0;', '''    paired=!strncmp(line,"dualpair ",9);
    if (paired) line+=9;
    plan=0;''')
    s=once(s,'            fast5=batch_mask','            dual_on=1;\n            fast5=batch_mask')
    s=once(s,'            a=public_mask(words,burst_n,cp,cfo,5);\n            b=public_mask(words,burst_n,cp,cfo,6);','''            dual_on=0;
            a=batch_mask(words,burst_n,cp,cfo,5,&fallback);
            b=batch_mask(words,burst_n,cp,cfo,6,&fallback);''')
    s=once(s,'    uint64_t prior_step=0, step=0;', '''    uint64_t prior_step=0, step=0, prior_t=0, prior_at=0;
    int prior_i=-2;''')
    s=once(s,'        uint64_t at = projected_at(origin, 2 * frame_cycles,', '''        uint64_t dispatch=sdr_cycles64();
        uint64_t at = projected_at(origin, 2 * frame_cycles,''')
    s=once(s,'            grid_links++;','''            /* Signed slack at dispatch for the second upcoming grid point. */
            int margin=(int)((int64_t)prior_at+(int64_t)llround(4*period)-(int64_t)dispatch-2*ms);
            if (!grid_links || margin<worst_margin) worst_margin=margin;
            if (!grid_links || margin>best_margin) best_margin=margin;
            ready40+=margin>=0;
            if (step==prior_step+1) one_step++;
            else if (step==prior_step+2) two_step++;
            else later++;
            grid_links++;''')
    s=once(s,'        prior_step=step;', '        prior_at=at;\n        prior_step=step;')
    s=once(s,'        wait_ticks+=sdr_cycles32()-stamp;', '''        /* Timestamp from the receiver, not the scheduled grid time. */
        if (prior_i==i-1 && t>prior_t) {
            uint64_t dt=t-prior_t;
            if (!valid_dt || dt<shortest) shortest=(unsigned)dt;
            if (dt>longest) longest=(unsigned)dt;
            above+=dt>40*ms;
            elapsed_dt+=dt;
            valid_dt++;
        }
        prior_t=t; prior_i=i;
        wait_ticks+=sdr_cycles32()-stamp;''')
    return once(s,'    gap_report(directed);',r'''    printf("DUAL pair=%d jobs=%u joins=%u busy=%u stack=%u one=%u two=%u later=%u count=%u above=%u min=%u max=%u total=%llu ready=%u worst=%d best=%d\n",
        paired,dual_submit,dual_join,dual_busy,dual_stack,one_step,two_step,later,
        valid_dt,above,shortest,longest,(unsigned long long)elapsed_dt,ready40,worst_margin,best_margin);
    dual_submit=dual_join=dual_busy=dual_stack=0;
    one_step=two_step=later=valid_dt=above=shortest=longest=ready40=0;
    elapsed_dt=0; worst_margin=best_margin=0;
    gap_report(directed);''')

if __name__=='__main__':
    a,b=[Path(n).resolve() for n in sys.argv[1:]]
    if a.parts[-5:]!=('src','apps','cell_scan','main','app_main.c') or b!=a.parents[3]/'components/lte_phy/dl_rar.c':
        raise ValueError('Expected staged public receiver')
    s=app(a.read_text(encoding='utf8'))
    d=transform(b.read_text(encoding='utf8'))
    a.write_text(s,encoding='utf8')
    b.write_text(d,encoding='utf8')
