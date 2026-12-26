"""Compile the actual recovery estimator and identity gate against synthetic epochs.

Run python test_recovery.py in a VS developer prompt or use --emit PATH to
generate a standalone translation unit for cl /std:c11 PATH.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

HERE = Path(__file__).resolve().parent

PREAMBLE = r"""
#include <assert.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifdef NDEBUG
#error These tests require active assertions
#endif
"""

# Feed the actual selected-identity block, bypassing RF and serial hardware.
GATE = r"""
enum { CS_FDD_NORMAL=0, CS_DEC=16, us=240 };
struct identity {
    int pci, half;
    struct { int pos; float cfo_hz; } pss;
    struct { int layout, sf; float metric; } sss;
};
static const char *selected(int epoch,int pci,int sf,int layout,float hz,float metric,int shift)
{
    struct identity id={0};
    struct cell { int pci; } cell={42};
    const struct cell *g=&cell;
    struct carrier { double initial; } jf={100};
    const char *status="none";
    int raw=0;
    double phase=0,age=(double)epoch+0.005;
    uint64_t at=UINT64_C(9000000000)+(uint64_t)epoch*1000000*us+5000*us;
    id.pci=pci;
    id.half=epoch&1;
    id.pss.pos=470;
    id.pss.cfo_hz=hz;
    id.sss.layout=layout;
    id.sss.sf=sf;
    id.sss.metric=metric;
    /* Position 470 has last raw sample 7535 or 7543 on the half grid. */
    uint64_t t=(uint64_t)((int64_t)at+104000-(id.half?7543:7535)*15+shift*us);
    @GATE@
    return status;
}
"""

TESTS = r"""
#define EXPECT(call,label) assert(strcmp((call),(label))==0)

static void clear_model(void) { memset(&rec,0,sizeof(rec)); }

/* Both endpoints of the slope range are inclusive. The two other gates
 * are strict, including disagreement between the held-out samples. */
static void limits(int sign)
{
    clear_model();
    for (int i=1;i<=5;i++) {
        EXPECT(recovery_add(i,sign*30*i+7,0),i==5?"fit":"pending");
    }
    assert(rec.active && rec.ppm==sign*30 && rec.bias==7);
    EXPECT(recovery_add(5,0,0),"epoch");
    EXPECT(recovery_add(4,0,0),"epoch");
    assert(rec.count==5 && rec.points[0].age==1 && rec.points[4].age==5);
    clear_model();
    for (int i=1;i<5;i++) EXPECT(recovery_add(i,sign*30.125*i,0),"pending");
    EXPECT(recovery_add(5,sign*30.125*5,0),"range");
    assert(!rec.active);
    for (int mode=0;mode<3;mode++) {
        clear_model();
        for (int i=1;i<=3;i++) EXPECT(recovery_add(i,0,0),"pending");
        EXPECT(recovery_add(4,-sign,-sign*3500),"pending");
        double phase=sign*(mode==0?1.0:0.875);
        double hz=sign*(mode==1?3500.0:3499.0);
        EXPECT(recovery_add(5,phase,hz),mode==0?"pair":mode==1?"delta":"fit");
        assert(rec.active==(mode==2));
    }
}

/* Every pair must be checked, including non-neighbors and cross pairs. */
static void all_edges(void)
{
    for (int j=1;j<5;j++) for (int i=0;i<j;i++) {
        clear_model();
        for (int k=0;k<5;k++) {
            double hz=k==i?-3500:k==j?3500:0;
            EXPECT(recovery_add(k+1,2*k,hz),k==4?"delta":"pending");
        }
        assert(!rec.active);
    }
}

/* Training epochs determine the fit, with no influence from either holdout. */
static void sliding(void)
{
    clear_model();
    EXPECT(recovery_add(1,5,0),"pending");
    EXPECT(recovery_add(2,7.5,0),"pending");
    EXPECT(recovery_add(4,11,0),"pending");
    EXPECT(recovery_add(9,21.5,0),"pending");
    EXPECT(recovery_add(12,27.75,0),"fit");
    assert(rec.ppm==2 && rec.bias==3);
    EXPECT(recovery_add(14,300,0),"pair");
    assert(rec.active && rec.ppm==2 && rec.bias==3);
    for (int i=15;i<=19;i++) {
        const char *status=recovery_add(i,4-3*i,0);
        assert(rec.points[0].age==((i==15)?4:(i==16)?9:(i==17)?12:(i==18)?14:15));
        if (i<19) {
            assert(strcmp(status,"fit")!=0);
            assert(rec.active && rec.ppm==2 && rec.bias==3);
        } else {
            assert(strcmp(status,"fit")==0);
            assert(rec.active && rec.ppm==-3 && rec.bias==4);
        }
    }
}

/* Missing identities leave the state alone. A rival discards the complete
 * model and the estimator needs five new independent epochs to recover. */
static void identity(void)
{
    clear_model();
    for (int i=1;i<=5;i++) {
        EXPECT(selected(i,42,5,0,100,0.5f,-2*i),i==5?"fit":"pending");
        assert(rec.points[i-1].phase==-2*i);
        assert(rec.points[i-1].age==i+0.005);
    }
    EXPECT(selected(6,43,5,0,100,0,0),"none");
    EXPECT(selected(7,42,0,0,100,0.5f,0),"layout");
    EXPECT(selected(8,42,5,1,100,0.5f,0),"layout");
    EXPECT(selected(9,42,5,0,7100,0.5f,0),"cfo");
    EXPECT(selected(10,42,5,0,-6900,0.5f,0),"cfo");
    assert(rec.active && rec.count==5 && rec.points[4].age==5.005);
    EXPECT(selected(11,43,5,0,100,0.5f,0),"rival");
    assert(!rec.active && rec.count==0 && rec.ppm==0 && rec.bias==0);
    for (int i=12;i<=16;i++) {
        EXPECT(selected(i,42,5,0,7099,0.5f,3*i),i==16?"fit":"pending");
        assert(rec.active==(i==16));
    }
    assert(fabs(rec.ppm-3)<1e-10 && fabs(rec.bias+0.015)<1e-10);
}

int main(void)
{
    limits(1);
    limits(-1);
    all_edges();
    sliding();
    identity();
    puts("PASS recovery signs, limits, ten pairs, holdouts, sliding, identity and reacquisition");
    return 0;
}
"""


def fragment(source, first, stop, include_stop=False):
    """Refuse a changed or ambiguous extraction boundary."""
    if source.count(first)!=1 or source.count(stop)!=1:
        raise ValueError(f"Check extraction markers {first!r} and {stop!r}")
    start = source.index(first)
    end = source.index(stop, start)
    return source[start:end+len(stop) if include_stop else end]


def source():
    """Use the firmware body and median helper verbatim without editing either."""
    inc = (HERE/"recovery.inc").read_text(encoding="ascii")
    clock = (HERE/"adapt_clock.h").read_text(encoding="ascii")
    model = fragment(inc, "typedef struct { double age, phase, hz;", 'return "fit";\n}', include_stop=True)
    gate = fragment(inc, "if (id.sss.metric>0)", '\n    }\n    printf("S5 sec=')
    return "\n".join((PREAMBLE, clock, model, GATE.replace("@GATE@",gate), TESTS))


class RecoveryTests(unittest.TestCase):
    def test_firmware(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"test_recovery.c"
            path.write_text(source(), encoding="ascii")
            if shutil.which("cl"):
                args = ["cl", "/nologo", "/std:c11", "/W4", path.name]
                exe = path.with_suffix(".exe")
            else:
                exe = Path(folder)/"recovery_host"
                args = ["cc", "-std=c11", "-Wall", "-Wextra", path.name, "-lm", "-o", str(exe)]
            subprocess.run(args,cwd=folder,check=True)
            subprocess.run([str(exe)],cwd=folder,check=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--emit", type=Path)
    args = parser.parse_args()
    if args.emit:
        args.emit.write_text(source(),encoding="ascii")
    else:
        unittest.main(argv=[__file__])
