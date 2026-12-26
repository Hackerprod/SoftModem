"""Assemble the optional adaptive host without modifying the upstream projects."""
from pathlib import Path
import subprocess
import sys

here = Path(__file__).resolve().parent
subprocess.run([sys.executable, str(here/'prepare_hold.py'), *sys.argv[1:]], check=True)
main = Path(sys.argv[2])/'main'
for name in ('adaptive.inc','adapt_clock.h','adapt_gate.h'):
    (main/name).write_bytes((here/name).read_bytes())


def edit(name, changes):
    """Fail on unexpected templates instead of silently changing the experiment."""
    p=main/name
    text=p.read_text()
    for old,new in changes:
        if text.count(old)!=1:
            raise ValueError(old)
        text=text.replace(old,new)
    p.write_text(text)


edit('bridge.c',[
    ('#include "pair.inc"', '#include "adaptive.inc"\n#include "pair.inc"'),
    ('delay_ms_rx == -3 || delay_ms_rx == -4', 'delay_ms_rx <= -3 && delay_ms_rx >= -6'),
    ('void microcore_rx_init(void)', '''/* Both modes share the queue and the same timing estimator. */
int sm_adapt_v1(int khz,int rounds,int ppb,int gap)
{
    if (ppb < -30000 || ppb > 30000 || (gap!=0 && gap!=1)) return -EINVAL;
    adapt_deadline=esp_timer_get_time()+110000000LL;
    return submit(khz,rounds,1,gap?-6:-5,ppb);
}
void microcore_rx_init(void)'''),
    ('ESP_ELFSYM_EXPORT(sm_hold_v1),','ESP_ELFSYM_EXPORT(sm_hold_v1),\n        ESP_ELFSYM_EXPORT(sm_adapt_v1),')
])
edit('pair.inc',[
    ('uint64_t t, phase=', 'if (delay_ms_rx<=-5 && adapt_expired(&s)) break;\n        uint64_t t, phase='),
    ('if (delay_ms_rx == -4)', 'if (delay_ms_rx<=-5) adapt_windows(&s,g,g.sum-corr*1e-6f*khz,ppb);\n            else if (delay_ms_rx == -4)')
])
