# SPDX-License-Identifier: AGPL-3.0-or-later
"""Add aggregate timers to staged public SI receiver only."""
from pathlib import Path
import sys
from make_gap import once
from make_cost_phy import transform

def app_cost(s):
    s=once(s,'static bool directed;', '''static bool directed;
/* Grid gaps are counted before capture including missed deadlines. */
static unsigned grid_skips, grid_bad, grid_links, si_cycles, mask_cycles, work_cycles;''')
    s=once(s,'    uint64_t earliest=directed', '    uint64_t prior_step=0, step=0;\n    uint64_t earliest=directed')
    s=once(s,'earliest, NULL), t;', '''earliest, &step), t;
        if (i) {
            grid_links++;
            if (step <= prior_step) grid_bad++;
            else grid_skips += (unsigned)(step - prior_step - 1);
        }
        prior_step=step;''')
    s=once(s,'    int len=esp_sdr_si_from_capture','    uint32_t stamp=sdr_cycles32();\n    int len=esp_sdr_si_from_capture')
    s=once(s,'    int g=si_used_cfi','    si_cycles+=sdr_cycles32()-stamp;\n    int g=si_used_cfi')
    s=once(s,'    unsigned a=public_mask','    stamp=sdr_cycles32();\n    unsigned a=public_mask')
    s=once(s,'    mask_bins[0][a]++;','    mask_cycles+=sdr_cycles32()-stamp;\n    mask_bins[0][a]++;')
    s=once(s,'        inspect_capture(s,b.words,cp,fallback_cfo);','''        uint32_t begin_work=sdr_cycles32();
        inspect_capture(s,b.words,cp,fallback_cfo);
        work_cycles+=sdr_cycles32()-begin_work;''')
    return once(s,'    gap_report(directed);',r'''    printf("GRID links=%u skips=%u bad=%u si=%u mask=%u work=%u mhz=%u\n",
        grid_links,grid_skips,grid_bad,si_cycles,mask_cycles,work_cycles,(unsigned)us);
    grid_links=grid_skips=grid_bad=si_cycles=mask_cycles=work_cycles=0;
    gap_report(directed);''')

if __name__=='__main__':
    app,phy=[Path(p).resolve() for p in sys.argv[1:3]]
    if app.parts[-5:]!=('src','apps','cell_scan','main','app_main.c') or phy!=app.parents[3]/'components/lte_phy/dl_rar.c':
        raise ValueError('Expected staged public receiver')
    if sys.argv[3:] not in ([],['active']):raise ValueError('Unknown option')
    a=app_cost(app.read_text(encoding='utf8'))
    b=transform(phy.read_text(encoding='utf8'),active=len(sys.argv)==4)
    app.write_text(a,encoding='utf8')
    phy.write_text(b,encoding='utf8')
