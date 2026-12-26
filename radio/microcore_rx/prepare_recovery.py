"""Build the isolated SF5 clock experiment on the consensus profile."""
from pathlib import Path
import subprocess
import sys
from prepare_acquisition import edit, here


def instrument(main):
    """Leave SF0 probes, later segments and non-joint calls unchanged."""
    (main / "recovery.inc").write_bytes((here / "recovery.inc").read_bytes())
    edit(main / "adaptive.inc", [
        ('#include "joint_windows.inc"', '#include "joint_windows.inc"\n#include "recovery.inc"'),
        ('    if (joint_active && segment==1) {', '''    bool recover=joint_active && segment==1;
    if (recover) {
        memset(&rec,0,sizeof(rec));
        recovery_max=0;'''),
        ('if (!measure && sec%5!=1 && sec%5!=3) continue;', '''bool probe5=recover && (sec%5==2 || sec%5==4);
        if (!measure && !probe5 && sec%5!=1 && sec%5!=3) continue;'''),
        ("if (remain<5*ms)", "if (!probe5 && remain<5*ms)"),
        ("r->negative,r->confirmed,r->nprb,r->ports,r->errors);\n        }\n    }\n}",
         """r->negative,r->confirmed,r->nprb,r->ports,r->errors);
        }
    }
    if (recover) printf("S5_MAX cycles=%lld\\n",(long long)recovery_max);
}"""),
        ('        uint64_t at=lead_time(target,g.origin,&clock,ppb);', '''        if (probe5) {
            recovery_probe(s,&g,&clock,lead_time(target+5*ms,g.origin,&clock,ppb),sec);
            continue;
        }
        uint64_t at=lead_time(target,g.origin,&clock,ppb);'''),
        ('            joint_window(s,g,sec,target,&clock,ppb);', '''            if (recover) recovery_window(s,g,sec,target,&clock,ppb);
            else joint_window(s,g,sec,target,&clock,ppb);'''),
    ])


if __name__ == "__main__":
    subprocess.run([sys.executable, str(here / "prepare_consensus.py"), *sys.argv[1:]], check=True)
    instrument(Path(sys.argv[2]) / "main")
