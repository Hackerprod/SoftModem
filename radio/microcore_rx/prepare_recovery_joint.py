"""Compare the two validated timing tracks with fixed and fitted carrier."""
from pathlib import Path
import subprocess
import sys
from prepare_acquisition import edit, here


def instrument(main):
    """Commit the absolute SF5 carrier only alongside a validated clock fit."""
    edit(main/"recovery.inc", [
        ("double ppm, bias;", "double ppm, bias, carrier;"),
        ("    rec.ppm=ppm;", """    /* Last three strong absolute observations, frozen until the next fit. */
    for (int i=0;i<3;i++) work[i]=p[i+2].hz;
    rec.carrier=adapt_median(work,3);
    rec.ppm=ppm;"""),
        ("Two independent histories on the same four buffers, with identical CFO.",
         "Two independent timing predictions crossed with two absolute CFO values."),
        ("static struct mib_branch br[2];", """static struct mib_branch br[4];
    uint64_t previous=0;
    const double carrier[2]={jf.initial,rec.active?rec.carrier:jf.initial};"""),
        ("for (int j=0;j<4;j++) {", "for (int j=0;j<2;j++) {"),
        ("if (adapt_expired(s)) return;", "if (adapt_expired(s)) break;"),
        ("uint64_t at=lead_time(target,g.origin,clock,ppb);", """/* Separate the two actual opportunities by at least four frames. */
        uint64_t next=target+(uint64_t)j*4*frame_cycles;
        if (j && previous+4*frame_cycles>next) next=previous+4*frame_cycles;
        uint64_t at=lead_time(next,g.origin,clock,ppb);
        previous=at;"""),
        ("int start[2], cp[2]={-1,-1};", "int start[2], cp[4]={-1,-1,-1,-1};"),
        ('char valid[3]="--";','char valid[5]="----";'),
        ("int first=(j+sec/5-1)&1;", "int first=(2*(sec/5-1)+j)%4;"),
        ("if (covered) for (int k=0;k<2;k++) {\n            int i=first^k;",
         "if (covered) for (int k=0;k<4;k++) {\n            int i=(first+k)%4;"),
        ("(uint64_t)pred[i],dt/frame_cycles,(float)jf.initial", "(uint64_t)pred[i&1],dt/frame_cycles,(float)carrier[i/2]"),
        ("cp=%d/%d active=%d covered=%d valid=%s hz=%.17g base=",
         "cp=%d/%d/%d/%d active=%d covered=%d valid=%s hz=%.17g/%.17g base="),
        ("cp[0],cp[1],rec.active,covered,valid,jf.initial,base);",
         "cp[0],cp[1],cp[2],cp[3],rec.active,covered,valid,carrier[0],carrier[1],base);"),
        ("    for (int i=0;i<2;i++) {\n        sdr_sleep_ms(5);",
         "    for (int i=0;i<4;i++) {\n        sdr_sleep_ms(5);"),
    ])
    edit(main/"adaptive.inc", [("if (end>target+275*ms)", "if (end>=target+275*ms)")])


if __name__=="__main__":
    subprocess.run([sys.executable,str(here/"prepare_recovery_grid.py"),*sys.argv[1:]],check=True)
    instrument(Path(sys.argv[2])/"main")
