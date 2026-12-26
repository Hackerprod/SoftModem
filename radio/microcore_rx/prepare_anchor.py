"""Build the isolated two-SF5 hypothesis profile over the acquisition diagnostics."""
from pathlib import Path
import subprocess
import sys

from prepare_acquisition import edit, here


def instrument(main):
    """Keep SF0 selection and the rest of the receiver as the primary path."""
    (main / "anchor.h").write_bytes((here / "anchor.h").read_bytes())
    edit(main / "pair.inc", [
        ("static int drift_pair", '#include "anchor.h"\n\nstatic int drift_pair'),
        ("    long mhz=", """    bool fallback=false;
    int candidates=0;
    bool experiment=acq_enabled() && rounds==ANCHOR_ROUNDS;
    long mhz="""),
        ("struct cs_ident id=gd.selected[1];", """struct cs_ident id=gd.selected[1];
        if (experiment && id.sss.sf==5 && id.sss.layout==CS_FDD_NORMAL &&
            id.sss.metric>0 && isfinite(id.pss.cfo_hz) && fabsf(id.pss.cfo_hz)<=50000) {
            int pos=(id.half?CS_DEC/2:0)+CS_DEC*id.pss.pos+CS_DEC-1;
            anchors[candidates++]=(anchor_t){
                t_boundary(t,pos),id.pss.cfo_hz,id.pci
            };
        }"""),
        ('    printf("PAIR acquired=', '''    if (experiment && !g.count && !s.errors && s.bursts==ANCHOR_CAPACITY)
        fallback=anchor_choose(&g,candidates,ppb);
    printf("PAIR acquired='''),
        ("            if (s.errors) finish_session();", """            /* Never continue a hypothesis into another segment. */
            if (fallback) {
                rc=finish_session();
                if (rc) failure(&s,rc);
            } else if (s.errors) finish_session();"""),
    ])


if __name__ == "__main__":
    subprocess.run([sys.executable, str(here / "prepare_acquisition.py"), *sys.argv[1:]], check=True)
    instrument(Path(sys.argv[2]) / "main")
