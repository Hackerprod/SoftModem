"""Assemble the passive joint-tracking extension on top of the validated long host."""
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
subprocess.run([sys.executable, str(here/'prepare_long.py'), *sys.argv[1:]],check=True)
main=Path(sys.argv[2])/'main'
for name in ('joint_windows.inc','joint_filter.h','joint_cp.h'):
    (main/name).write_bytes((here/name).read_bytes())

def edit(name, changes):
    """Reject unexpected changes to the underlying receiver templates."""
    path=main/name
    src=path.read_text()
    for before,after in changes:
        if src.count(before)!=1:
            raise ValueError(before)
        src=src.replace(before,after)
    path.write_text(src)

edit('bridge.c',[
    ('#include "rx_scan.inc"', '''/* Worker-local tracking persists between the three calls. */
#include "joint_filter.h"
static joint_t jf;
static bool joint_active;
static double filtered_hz, filtered_error;
static int last_cp;
#include "rx_scan.inc"'''),
    ('        if (!rc && delay_ms_rx<=-8) {','''        bool requested_joint=delay_ms_rx<=-7 && !g_request.fast;
        if (delay_ms_rx>=-7) joint_active=requested_joint;
        if (!rc && delay_ms_rx<=-8) {'''),
    ('if (part!=session.expected ||','if (requested_joint!=joint_active || part!=session.expected ||'),
    ('void microcore_rx_init(void)', '''int sm_joint_v1(int khz,int rounds,int ppb,int part)
{
    if (part<1 || part>3 || ppb < -30000 || ppb > 30000) return -EINVAL;
    return submit(khz,rounds,0,-6-part,ppb);
}
void microcore_rx_init(void)'''),
    ('ESP_ELFSYM_EXPORT(sm_long_v1),','ESP_ELFSYM_EXPORT(sm_long_v1),\n        ESP_ELFSYM_EXPORT(sm_joint_v1),')
])
edit('rx_scan.inc',[
    ('br->errors++; failure(s, -EBADMSG); br->streak = 0; return;', '''/* A bad broadcast payload is not a transport error. A joint trial
         * keeps the CRC count but rejects this payload and resets its history. */
        if (!joint_active) {br->errors++; failure(s,-EBADMSG);}
        else {br->samples=0; br->confirmed=0;}
        br->streak=0; return;'''),
    ('int64_t offset = (int64_t)at','last_cp=-1;\n    int64_t offset = (int64_t)at'),
    ('br->cp_locked += locked;', 'last_cp=cp;\n    br->cp_locked += locked;')
])
edit('adaptive.inc',[
    ('/* Evaluate a reference', '#include "joint_windows.inc"\n\n/* Evaluate a reference'),
    ('int accepted=adapt_update(clock,age,observed);',r'''int accepted=adapt_update(clock,age,observed);
        if (joint_active && accepted) {
            /* PSS sees the raw RF-corrected samples. Subtract the current digital
             * estimate once. Preserve the reference cascade as an independent arm. */
            double post=observed-adapt_predict(clock,age);
            int kept=joint_update(&jf,age,id.pss.cfo_hz,post);
            double innovation=id.pss.cfo_hz-filtered_hz;
            if (kept && (jf.count==1 || fabs(innovation)<7000.0)) {
                if (jf.count==1) filtered_error=innovation;
                else filtered_error+=0.05*(innovation-filtered_error);
                if (fabs(filtered_error)>400.0) filtered_hz+=0.05*filtered_error;
            }
            printf("CFO sec=%d hz=%.4f post=%.5f kept=%d\n",sec,id.pss.cfo_hz,post,kept);
        }'''),
    ('if (segment>1)', '''if (joint_active && segment==1) {
        joint_init(&jf,residual_cfo);
        filtered_hz=residual_cfo;
        filtered_error=0;
    }
    if (segment>1)'''),
    ('for (int j=0;j<8;j++) {','''if (joint_active) {
            joint_window(s,g,sec,target,&clock,ppb);
            if (s->errors) return;
            continue;
        }
        for (int j=0;j<8;j++) {''')
])
