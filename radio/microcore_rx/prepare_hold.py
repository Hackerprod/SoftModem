"""Expose a separate, frozen-slope longevity test with the original fixed bias arm."""
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
subprocess.run([sys.executable, str(here/'prepare_pair.py'), *sys.argv[1:]], check=True)
main = Path(sys.argv[2])/'main'
(main/'hold.inc').write_text((here/'hold.inc').read_text())
q = main/'pair.inc'
src = q.read_text()
mark = 'paired_windows(&s,g,g.sum-corr*1e-6f*khz,ppb);'
assert src.count(mark)==1
q.write_text(src.replace(mark,'if (delay_ms_rx == -4) hold_windows(&s,g,g.sum-corr*1e-6f*khz,ppb);\n            else '+mark))
path = main/'bridge.c'
b = path.read_text()
for before, after in [
    ('#include "pair.inc"', '#include "hold.inc"\n#include "pair.inc"'),
    ('if (!rc && delay_ms_rx == -3)', 'if (!rc && (delay_ms_rx == -3 || delay_ms_rx == -4))'),
    ('void microcore_rx_init(void)', '''/* No timing feedback during the 30 second hold. */
int sm_hold_v1(int khz, int rounds, int ppb)
{
    if (ppb < -30000 || ppb > 30000) return -EINVAL;
    return submit(khz, rounds, 1, -4, ppb);
}
void microcore_rx_init(void)'''),
    ('ESP_ELFSYM_EXPORT(sm_pair_v1),', 'ESP_ELFSYM_EXPORT(sm_pair_v1),\n        ESP_ELFSYM_EXPORT(sm_hold_v1),')
]:
    if b.count(before) != 1:
        raise ValueError(before)
    b = b.replace(before, after)
path.write_text(b)
