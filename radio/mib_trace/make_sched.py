# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instrument the public receiver without changing the acquisition gates."""
from make_gap import once
from pathlib import Path
import sys

STATE = """
/* The shadow decode must not contribute any PHY measurement. */
static __typeof__(gap_session) saved_gap;
static __typeof__(cost_session) saved_cost;
static unsigned saved_grants;
void sched_save(void);
void sched_restore(void);
void sched_save(void)
{
    saved_gap=gap_session; saved_cost=cost_session; saved_grants=public_grants;
}
void sched_restore(void)
{
    gap_session=saved_gap; cost_session=saved_cost; public_grants=saved_grants;
    memset(&saved_gap,0,sizeof(saved_gap));
    memset(&saved_cost,0,sizeof(saved_cost));
    saved_grants=0;
}
"""

def schedule(s):
    anchor='static void inspect_capture('
    s=once(s,anchor,'''/* 0 original, 1 paired check, 2 omit diagnostic probes only. */
static unsigned plan, cp_ticks, pss_ticks, crs_ticks, probes_run, wait_ticks, plan_ticks;
extern void sched_save(void);
extern void sched_restore(void);
'''+Path(__file__).with_name('sched_probe.inc').read_text()+'\n'+anchor)
    s=once(s,'    mask_bins[0][a]++;','''    if (plan==1) probe_check(rc,&vote,g,len,payload,a,b);
    mask_bins[0][a]++;''')
    s=once(s,'    directed = strncmp(line,','''    plan=0;
    if (!strncmp(line,"pair ",5)) { plan=1; line+=5; }
    else if (!strncmp(line,"fast ",5)) { plan=2; line+=5; }
    directed = strncmp(line,''')
    s=once(s,'        uint64_t at = projected_at(origin, 2 * frame_cycles,','''        uint32_t stamp=sdr_cycles32();
        uint64_t at = projected_at(origin, 2 * frame_cycles,''')
    s=once(s,'        prior_step=step;', '''        prior_step=step;
        plan_ticks+=sdr_cycles32()-stamp;
        stamp=sdr_cycles32();''')
    s=once(s,'        s->si_cap++;','''        wait_ticks+=sdr_cycles32()-stamp;
        s->si_cap++;''')
    s=once(s,'        int cp = esp_sdr_dl_refine_cp_status(b.words, burst_n, nominal, cp_span, false, &locked);','''        stamp=sdr_cycles32();
        int cp = esp_sdr_dl_refine_cp_status(b.words, burst_n, nominal, cp_span, false, &locked);
        cp_ticks+=sdr_cycles32()-stamp;''')
    lo=s.index('        pss_cfi(s, b.words, pci, nominal, cp, locked);')
    hi=s.index('        /* Reconstruct the actual frame',lo)
    probes=s[lo:hi].replace('        int start = -1, sf = -1;', '''        pss_ticks+=sdr_cycles32()-stamp;
        stamp=sdr_cycles32();
        int start = -1, sf = -1;''').replace('        if (!s->regs) continue;\n','')
    s=s[:lo]+'''        if (plan==1) probe_fast(b.words,cp,fallback_cfo);
        if (plan!=2) {
            probes_run++;
            stamp=sdr_cycles32();
'''+''.join('    '+line for line in probes.splitlines(True))+'''            crs_ticks+=sdr_cycles32()-stamp;
        }
        if (!s->regs) continue;
'''+s[hi:]
    return once(s,'    gap_report(directed);',r'''    printf("SCHED plan=%u cp=%u pss=%u crs=%u probes=%u wait=%u project=%u pairs=%u diff=%u errors=%u valid=%u\n",
        plan,cp_ticks,pss_ticks,crs_ticks,probes_run,wait_ticks,plan_ticks,probe_pairs,probe_diff,probe_errors,probe_valid);
    cp_ticks=pss_ticks=crs_ticks=probes_run=wait_ticks=plan_ticks=0;
    probe_pairs=probe_diff=probe_errors=probe_valid=0;
    gap_report(directed);''')

if __name__=='__main__':
    app,phy=[Path(p).resolve() for p in sys.argv[1:]]
    if app.parts[-5:]!=('src','apps','cell_scan','main','app_main.c') or phy!=app.parents[3]/'components/lte_phy/dl_rar.c':
        raise ValueError('Expected staged public receiver')
    a=schedule(app.read_text(encoding='utf8'))
    b=once(phy.read_text(encoding='utf8'),'unsigned public_grants;', 'unsigned public_grants;\n'+STATE)
    app.write_text(a,encoding='utf8')
    phy.write_text(b,encoding='utf8')
