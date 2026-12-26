"""Layer a held out consensus rescue over the traced six round receiver."""
import subprocess
import sys
from pathlib import Path

from prepare_acquisition import edit, here


def instrument(main):
    """Commit the replacement seed only after unanimous validation and projection."""
    (main / "consensus.h").write_bytes((here / "consensus.h").read_bytes())
    edit(main / "pair_trace.h", [
        ("    bool enabled;", """    bool enabled, rescued;
    int original;
    const char *prior;"""),
        ("    pair_trace.ppb=ppb;", "    pair_trace.original=ppb;\n    pair_trace.ppb=ppb;"),
        ('    printf("CHOICE count=', r'''    printf("SEED original=%d effective=%d state=%s prior=%s\n",
           pair_trace.original,pair_trace.ppb,pair_trace.rescued?"rescued":"unchanged",
           pair_trace.prior?pair_trace.prior:pair_trace.state);
    printf("CHOICE count='''),
    ])
    edit(main / "pair.inc", [
        ("static int drift_pair", '#include "consensus.h"\n\nstatic int drift_pair'),
        ("""    if (experiment && !g.count && !s.errors && s.bursts==ANCHOR_CAPACITY)
        fallback=anchor_choose(&g,candidates,ppb);""",
         """    if (experiment && !g.count && !s.errors && s.bursts==ANCHOR_CAPACITY) {
        fallback=anchor_choose(&g,candidates,ppb);
        pair_trace.prior=pair_trace.state;
        int fitted=0;
        int fit=fallback?0:consensus_seed(candidates,&fitted);
        if (fit<0) {
            printf("CONSENSUS allocation_error=%d\\n",fit);
            failure(&s,fit);
        }
        /* The local ppb feeds PAIR, session initialization and all windows. */
        if (fit>0 && anchor_choose(&g,candidates,fitted)) {
            ppb=fitted;
            pair_trace.ppb=ppb;
            pair_trace.rescued=true;
            fallback=true;
        }
    }"""),
    ])


if __name__ == "__main__":
    subprocess.run([sys.executable, str(here / "prepare_pair_trace.py"), *sys.argv[1:]], check=True)
    instrument(Path(sys.argv[2]) / "main")
