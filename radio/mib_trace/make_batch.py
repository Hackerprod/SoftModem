# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pair original and shared-transform control checks on each public opportunity."""
from pathlib import Path
from make_gap import once
import sys

def patch(app,active):
    src=once(app,'static bool directed;', '''static bool directed;
extern unsigned batch_mask(const uint32_t *,int,int,float,int,unsigned *);
static unsigned old_ticks,new_ticks,order_ab,order_ba,diff5,diff6,errors,fallback,positive;
enum { BATCH_ONLY = %d };'''%active)
    src=once(src,'''    stamp=sdr_cycles32();
    unsigned a=public_mask(words,burst_n,cp,cfo,5);
    unsigned b=public_mask(words,burst_n,cp,cfo,6);
    mask_cycles+=sdr_cycles32()-stamp;''','''    /* Rotate order by actual attempt. Both probes retain the negative control. */
    unsigned a=0,b=0,fast5=0,fast6=0;
    int reverse=(s->si_attempts%2)==0;
    if (!BATCH_ONLY) {
        if (reverse) order_ba++;
        else order_ab++;
    }
    for (int pass=0;pass<(BATCH_ONLY ? 1 : 2);pass++) {
        if (BATCH_ONLY || (pass ^ reverse)) {
            stamp=sdr_cycles32();
            fast5=batch_mask(words,burst_n,cp,cfo,5,&fallback);
            fast6=batch_mask(words,burst_n,cp,cfo,6,&fallback);
            new_ticks+=sdr_cycles32()-stamp;
        } else {
            stamp=sdr_cycles32();
            a=public_mask(words,burst_n,cp,cfo,5);
            b=public_mask(words,burst_n,cp,cfo,6);
            old_ticks+=sdr_cycles32()-stamp;
        }
    }
    mask_cycles=old_ticks+new_ticks;
    if (BATCH_ONLY) { a=fast5; b=fast6; }
    else { diff5+=a!=fast5; diff6+=b!=fast6; }
    errors+=((a|b|fast5|fast6)&8U)!=0;
    positive+=(a==1 || a==2 || a==4) && b==0;''')
    return once(src,'    gap_report(directed);',r'''    printf("BATCH only=%d old=%u new=%u ab=%u ba=%u d5=%u d6=%u err=%u fallback=%u pos=%u\n",
        BATCH_ONLY,old_ticks,new_ticks,order_ab,order_ba,diff5,diff6,errors,fallback,positive);
    old_ticks=new_ticks=order_ab=order_ba=diff5=diff6=errors=fallback=positive=0;
    gap_report(directed);''')

if __name__=='__main__':
    app,phy=[Path(p).resolve() for p in sys.argv[1:3]]
    if app.parts[-5:]!=('src','apps','cell_scan','main','app_main.c') or phy!=app.parents[3]/'components/lte_phy/dl_rar.c':
        raise ValueError('Expected staged public receiver')
    if sys.argv[3:] not in ([],['only']):raise ValueError('Unknown option')
    a=patch(app.read_text(encoding='utf8'),len(sys.argv)==4)
    anchor='unsigned public_grants;'
    b=once(phy.read_text(encoding='utf8'),anchor,Path(__file__).with_name('batch_mask.inc').read_text()+'\n'+anchor)
    app.write_text(a,encoding='utf8')
    phy.write_text(b,encoding='utf8')
