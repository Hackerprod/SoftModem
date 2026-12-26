"""Add RAM diagnostics to the first joint segment without changing the detector."""
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent


def edit(path, rules):
    """Fail on template drift before writing the instrumented source."""
    src = path.read_text()
    for old, new in rules:
        if src.count(old) != 1:
            raise ValueError(f"{path.name}: expected one match for {old!r}")
        src = src.replace(old, new)
    path.write_text(src)


def instrument(main):
    """Keep the original branches authoritative and defer all new output to exit."""
    header = "acquisition_diag.h"
    (main / header).write_bytes((here / header).read_bytes())
    edit(main / "pair.inc", [
        ("    long mhz=", """    if (acq_enabled()) {
        memset(acq_bins,0,sizeof(acq_bins));
        memset(&probe_counts,0,sizeof(probe_counts));
    }
    long mhz="""),
        ("if (rc) return rc;", "if (rc) {acq_dump(); return rc;}"),
        ("        uint64_t t, phase=", """        struct acq_bin *bin=acq_enabled()?&acq_bins[i%phases][(i/phases)&1]:NULL;
        if (bin) bin->attempts++;
        uint64_t t, phase="""),
        ("false,&b,&t)) continue;", "false,&b,&t)) {if (bin) bin->capture++; continue;}"),
        ("< CS_PSS_MIN) continue;", "< CS_PSS_MIN) {if (bin) bin->pss++; continue;}"),
        ("struct cs_ident id=gd.selected[1];", """if (bin) acq_selection(bin,&gd);
        struct cs_ident id=gd.selected[1];"""),
        ('            printf("END errors=', '            acq_dump();\n            printf("END errors='),
        ('\n    printf("END errors=', '\n    acq_dump();\n    printf("END errors='),
    ])
    edit(main / "adaptive.inc", [
        ('#include "joint_windows.inc"', '#include "joint_windows.inc"\n#include "acquisition_diag.h"'),
        ("    double first_error=0;", """    struct probe_diag *diag=acq_enabled()?&probe_counts:NULL;
    double first_error=0;"""),
        ("(1000*sec+950)*ms) break;", "(1000*sec+950)*ms) {if (diag) diag->budget++; break;}"),
        ("        if (!capture(s,request,false,&b,&t)) {", """        if (diag) diag->attempts++;
        if (!capture(s,request,false,&b,&t)) {
            if (diag) diag->capture++;"""),
        ("< CS_PSS_MIN) {", "< CS_PSS_MIN) {\n            if (diag) diag->pss++;"),
        ("if (quality<0) {", "if (quality<0) {\n            if (diag) diag->identity++;"),
        ("if (!quality) {pending=0; continue;}", """if (!quality) {
            if (diag) acq_weak(&gd.winner[1],g->pci);
            pending=0; continue;
        }"""),
        ("if (fabs(innovation)>=2) {pending=0; continue;}", """if (fabs(innovation)>=2) {
                if (diag) diag->innovation++;
                pending=0; continue;
            }"""),
        ("if (!attempt) {first_error=innovation;pending=1;continue;}", """if (!attempt) {
                if (diag) diag->waiting++;
                first_error=innovation;pending=1;continue;
            }"""),
        ("if (!pending || fabs(first_error-innovation)>=2) break;", """if (!pending || fabs(first_error-innovation)>=2) {
                if (diag) {
                    if (!pending) diag->no_prior++;
                    else diag->disagreement++;
                }
                break;
            }"""),
        ("if (joint_active && accepted) {", """if (diag) {
            if (accepted) diag->ok++;
            else diag->outlier++;
        }
        if (joint_active && accepted) {"""),
    ])


if __name__ == "__main__":
    subprocess.run([sys.executable, str(here / "prepare_joint.py"), *sys.argv[1:]], check=True)
    instrument(Path(sys.argv[2]) / "main")
