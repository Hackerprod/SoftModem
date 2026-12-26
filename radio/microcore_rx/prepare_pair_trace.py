"""Generate a passive RAM trace over the unmodified anchor profile."""
from pathlib import Path
import subprocess
import sys

from prepare_acquisition import edit, here


def instrument(main):
    """Attach observations at the existing decisions, preserving the original gates."""
    (main / "pair_trace.h").write_bytes((here / "pair_trace.h").read_bytes())
    edit(main / "anchor.h", [
        ("static anchor_t anchors[ANCHOR_CAPACITY];",
         'static anchor_t anchors[ANCHOR_CAPACITY];\n#include "pair_trace.h"'),
        ("if (last<0) return false;", """if (last<0) {
        pair_trace.state="no_pair";
        return false;
    }"""),
        ("if (member[i] && !anchor_match(i,j,period,&residual)) return false;",
         """if (member[i] && !anchor_match(i,j,period,&residual)) {
                pair_trace.state="ambiguous";
                return false;
            }"""),
        ('    printf("ANCHOR hypothesis=', '''    pair_trace.state="chosen";
    pair_trace.first=first;
    pair_trace.last=last;
    pair_trace.now=now;
    pair_trace.origin=g->origin;
    printf("ANCHOR hypothesis='''),
    ])
    edit(main / "adaptive.inc", [
        ('#include "acquisition_diag.h"', '#include "acquisition_diag.h"\n#include "anchor.h"'),
        ("        if (quality==1) {", """        /* Include rejected weak observations before the innovation test. */
        if (pair_trace.enabled && pair_trace.used<TRACE_REFS) {
            pair_trace.refs[pair_trace.used++]=(trace_ref_t){
                at-g->origin,observed,prediction,observed-prediction,sec,attempt,quality
            };
        }
        if (quality==1) {"""),
    ])
    edit(main / "pair.inc", [
        ('#include "anchor.h"', '/* Anchor definitions are loaded before adapt_probe. */'),
        ("    long mhz=", "    trace_begin(experiment,ppb);\n    long mhz="),
        ("            anchors[candidates++]=", """            /* Both indices use zero based sweep order. */
            pair_trace.burst[candidates]=i;
            pair_trace.count=candidates+1;
            anchors[candidates++]="""),
        ("    if (experiment && !g.count", """    if (experiment && g.count) pair_trace.state="direct";
    if (experiment && !g.count"""),
        ("if (rc) {acq_dump();", "if (rc) {trace_dump(); acq_dump();"),
        ("\n            acq_dump();", "\n            trace_dump();\n            acq_dump();"),
        ("\n    acq_dump();", "\n    trace_dump();\n    acq_dump();"),
    ])


if __name__ == "__main__":
    subprocess.run([sys.executable, str(here / "prepare_anchor.py"), *sys.argv[1:]], check=True)
    instrument(Path(sys.argv[2]) / "main")
