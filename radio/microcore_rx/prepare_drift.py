"""Build an isolated passive timing profile on top of the original RX adapter."""
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
subprocess.run([sys.executable, str(here/'prepare.py'), *sys.argv[1:]], check=True)
main = Path(sys.argv[2])/'main'


def patch(source, before, after):
    """Reject source drift rather than silently instrumenting a different path."""
    if source.count(before) != 1:
        raise ValueError(before)
    return source.replace(before, after)


with (main/'pss.c').open('a') as file:
    file.write('\n'+(here/'peak.inc').read_text()+'\n')
(main/'sweep.inc').write_text((here/'sweep.inc').read_text())
b = (main/'bridge.c').read_text()
b = patch(b, '#include "rx_scan.inc"', '''static int delay_ms_rx = -2;
#include "rx_scan.inc"
#include "sweep.inc"''')
b = patch(b, 'rounds; int fast;', 'rounds; int fast; int delay;')
b = patch(b, 'if (!rc) rc = receive(', '''delay_ms_rx = g_request.delay;
        if (!rc && delay_ms_rx == -1) rc = drift_sweep(g_request.khz, g_request.rounds);
        else if (!rc) rc = receive(''')
b = patch(b, 'int sm_rx_v1(int khz, int rounds, int fast)', 'static int submit(int khz, int rounds, int fast, int delay)')
b = patch(b, 'g_request.fast = fast;', 'g_request.fast = fast;\n    g_request.delay = delay;')
b = patch(b, 'void microcore_rx_init(void)', '''int sm_rx_v1(int khz, int rounds, int fast) { return submit(khz, rounds, fast, -2); }

/* -1 selects independent timing probes. Nonnegative ages select paired MIB. */
int sm_drift_v1(int khz, int rounds, int delay)
{
    if (delay < -1 || delay > 7000) return -EINVAL;
    return submit(khz, rounds, 1, delay);
}
void microcore_rx_init(void)''')
b = patch(b, 'ESP_ELFSYM_EXPORT(sm_rx_v1),', 'ESP_ELFSYM_EXPORT(sm_rx_v1),\n        ESP_ELFSYM_EXPORT(sm_drift_v1),')
(main/'bridge.c').write_text(b)
s = (main/'rx_scan.inc').read_text()
s = patch(s,'uint64_t anchor = g.origin;', '''/* Wait only for the remaining age. Preserve the original frame grid. */
            if (delay_ms_rx >= 0) {
                int64_t remaining = ((int64_t)g.origin - (int64_t)sdr_cycles64()) / ms + delay_ms_rx;
                if (remaining > 0) sdr_sleep_ms(remaining);
            }
            uint64_t anchor = g.origin;''')
s = patch(s,'if (fast && k != opportunities - 1) continue;', '''if (delay_ms_rx < 0 && fast && k != opportunities - 1) continue;
                int previous_hits = s.pss_hits;''')
s = patch(s,'if (!fast) {\n                            /* Score', 'if (!fast || delay_ms_rx >= 0) {\n                            /* Score')
s = patch(s,'anchor = measured;',r'''if (delay_ms_rx >= 0)
                                printf("REF k=%d frame=%lu age=%d origin=%ld previous=%ld prior=%d\n",
                                    k,(unsigned long)frame_index,age_ms,(long)((int64_t)measured-(int64_t)at),
                                    (long)residual,previous_hits);
                            anchor = measured;''')
s = patch(s,'if (!fast && s.pss_hits > 0)', 'if (delay_ms_rx >= 0 ? previous_hits > 0 : (!fast && s.pss_hits > 0))')
s = patch(s,'float p95 = fast ? -1', 'float p95 = (fast && delay_ms_rx < 0) ? -1')
s = patch(s,'int decoded_start = cp;',r'''if (delay_ms_rx >= 0)
        printf("CP frame=%lu arm=%d start=%d delta=%d lock=%d\n",
               (unsigned long)frame,branch,start,cp-start,locked);
    int decoded_start = cp;''')
(main/'rx_scan.inc').write_text(s)
