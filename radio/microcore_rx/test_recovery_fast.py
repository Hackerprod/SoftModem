"""Run the 54 original quality vectors against both detector paths on the host."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from prepare_recovery_fast import detector, here


COMPARE = r"""
        struct sss_global_diag tracking;
        sss_tracking_detect(x[0],a,x[1],b,&h,&tracking);
        /* Compare scalar object representations only. Never compare struct padding. */
        for (int armtest=0;armtest<2;armtest++) {
            const struct cs_ident *lhs=armtest?&d.selected[1]:&d.winner[1];
            const struct cs_ident *rhs=armtest?&tracking.selected[1]:&tracking.winner[1];
#define SAME(field) do { if (memcmp(&lhs->field,&rhs->field,sizeof(lhs->field))) { \
    printf("Mismatch vector=%d selected=%d field=%s\n",i,armtest,#field); return 7; } } while (0)
            SAME(pss.metric); SAME(pss.cfo_hz); SAME(pss.nid2); SAME(pss.pos);
            float diff1=fabsf(lhs->sss.metric-rhs->sss.metric);
            float diff2=fabsf(lhs->sss.second-rhs->sss.second);
            if (diff1>maximum) maximum=diff1;
            if (diff2>maximum) maximum=diff2;
            changed[armtest]+=diff1!=0 || diff2!=0;
            if (!(diff1<=1e-5f && diff2<=1e-5f)) return 9;
            SAME(sss.nid1); SAME(sss.sf);
            SAME(sss.layout); SAME(pci); SAME(half);
#undef SAME
        }
        if (tracking.accepted[1]!=d.accepted[1]) {
            printf("Mismatch vector=%d accepted\n",i);
            return 8;
        }
"""


def run():
    """Use a private build directory and the same optimization flags as the receiver."""
    base = here.parent/"placa_sss_latencia"
    src = base/"overlay/apps/cell_scan/main"
    shim = here.parent/"contraste_sf5"
    with tempfile.TemporaryDirectory() as folder:
        main = Path(folder)
        for name in ("pss.c","sss.c","cell_search.h","synth.c"):
            shutil.copyfile(src/name,main/name)
        for name in ("banco.c","compat.h"):
            shutil.copyfile(shim/name,main/name)
        detector(main)
        test = (base/"tests/quality.c").read_text()
        tag = "        struct cs_ident rep=d.winner[0];"
        if test.count(tag)!=1 or "i<54" not in test:
            raise ValueError("Unexpected quality test format")
        test = test.replace("../../contraste_sf5/banco.c","banco.c").replace(tag,COMPARE+tag)
        # quality.c compares SSS metrics to 1e-5. Also report exact differences.
        test = test.replace("int clean=0", "int changed[2]={0}; float maximum=0; int clean=0")
        test = test.replace('puts("PASS");',r'''printf("SSS numeric differences winner=%d selected=%d max=%.9g\n",changed[0],changed[1],maximum);
    puts("PASS");''')
        (main/"quality.c").write_text(test)
        compiler = os.environ.get("CC","cl" if shutil.which("cl") else "cc")
        cmd = [compiler]
        if Path(compiler).stem=="zig":
            cmd.append("cc")
        cmd += ["-std=gnu11","-O2","-ffast-math","-D_USE_MATH_DEFINES","-include","compat.h",
                "quality.c","pss.c","sss.c","synth.c","-lm","-o","quality.exe"]
        if Path(compiler).stem=="cl":
            cmd = [compiler,"/nologo","/std:c11","/O2","/fp:fast","/D_USE_MATH_DEFINES",
                   "/FIcompat.h","quality.c","pss.c","sss.c","synth.c","/Fe:quality.exe"]
        subprocess.run(cmd,cwd=main,check=True)
        subprocess.run([str(main/"quality.exe")],cwd=main,check=True)


if __name__=="__main__":
    run()
