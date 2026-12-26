"""Build the normalized-only tracking detector without changing acquisition."""
from pathlib import Path
import subprocess
import sys
from prepare_acquisition import edit, here


def detector(main):
    """Clone the full search and omit only unused diagnostic correlations."""
    src = (main/"sss.c").read_text()
    body = src[src.index("void sss_global_detect("):src.index("\nvoid sss_detect(")]
    loop = "for (int arm = 0; arm < 4; arm++)"
    if body.count(loop)!=4 or not body.endswith("}"):
        raise ValueError("Unexpected detector loops")
    clone = body.replace("sss_global_detect(", "sss_tracking_detect(")
    clone = clone.replace(loop, "for (int arm = 1; arm < 2; arm++)")
    # Keep the energy permutation and its guard outside the hypothesis loop.
    remove = ["int q = (17 * k) % 62;", "rr[0] +=", "rr[2] +=", "rr[3] +="]
    lines = clone.splitlines()
    for prefix in remove:
        matches = [line for line in lines if line.startswith(" "*24+prefix)]
        if len(matches)!=1:
            raise ValueError(prefix)
        lines.remove(matches[0])
    clone = "\n".join(lines)
    if clone.count("int q =")!=1 or clone.count("rr[1] +=")!=1:
        raise ValueError("Unexpected correlation structure")
    edit(main/"sss.c", [(body,body+"\n\n/* Preserve every hypothesis for the normalized tracking arm. */\n"+clone)])
    header = (main/"cell_search.h").read_text()
    start = header.index("void sss_global_detect(")
    proto = header[start:header.index(";",start)+1]
    edit(main/"cell_search.h", [(proto,proto+"\n"+proto.replace("sss_global_detect","sss_tracking_detect"))])


def instrument(main):
    """Route only the first joint segment through the tracking detector."""
    detector(main)
    call = "sss_global_detect(g_x0,n,g_x1,m,&h,&gd);"
    fast = call.replace("sss_global_detect","sss_tracking_detect")
    edit(main/"adaptive.inc", [(call, "if (joint_active && delay_ms_rx==-7) "+fast+"\n        else "+call)])
    edit(main/"recovery.inc", [
        (call, fast),
        ("Reserve 650 ms for the measured 570 ms path", "Reserve 800 ms for the initial tracking budget"),
        ("recovery_max>650*ms?recovery_max:650*ms","recovery_max>800*ms?recovery_max:800*ms"),
    ])


if __name__=="__main__":
    subprocess.run([sys.executable,str(here/"prepare_recovery.py"),*sys.argv[1:]],check=True)
    instrument(Path(sys.argv[2])/"main")
