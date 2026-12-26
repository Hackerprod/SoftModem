"""Add paired capture scheduling to the passive drift host."""
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
subprocess.run([sys.executable, str(here/'prepare_drift.py'), *sys.argv[1:]], check=True)
main = Path(sys.argv[2])/'main'
for name in ('pair.inc', 'windows.inc'):
    (main/name).write_text((here/name).read_text())
path = main/'bridge.c'
b = path.read_text()
for before, after in [
    ('#include "sweep.inc"', '#include "sweep.inc"\n#include "windows.inc"\n#include "pair.inc"'),
    ('int fast; int delay;', 'int fast; int delay; int ppb;'),
    ('if (!rc && delay_ms_rx == -1)', '''if (!rc && delay_ms_rx == -3) rc = drift_pair(g_request.khz, g_request.rounds, g_request.ppb);
        else if (!rc && delay_ms_rx == -1)'''),
    ('int fast, int delay)', 'int fast, int delay, int ppb)'),
    ('g_request.delay = delay;', 'g_request.delay = delay;\n    g_request.ppb = ppb;'),
    ('rounds, fast, -2);','rounds, fast, -2, 0);'),
    ('rounds, 1, delay);','rounds, 1, delay, 0);'),
    ('void microcore_rx_init(void)', '''/* The slope is supplied at run time in parts per billion. */
int sm_pair_v1(int khz, int rounds, int ppb)
{
    if (ppb < -30000 || ppb > 30000) return -EINVAL;
    return submit(khz, rounds, 1, -3, ppb);
}
void microcore_rx_init(void)'''),
    ('ESP_ELFSYM_EXPORT(sm_rx_v1),', 'ESP_ELFSYM_EXPORT(sm_rx_v1),\n        ESP_ELFSYM_EXPORT(sm_pair_v1),')
]:
    if b.count(before) != 1:
        raise ValueError(before)
    b = b.replace(before, after)
path.write_text(b)
