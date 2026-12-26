"""Repeat the same tune twice, recording the reset hold separately."""
import time, sys, json
from pathlib import Path
import serial
import collect_center as collector
from collect_pbch import FIELDS

TRACE = (FIELDS-set('cp0 cp1 q0 q1 cpok'.split())) | set('med_mhz delta_mhz h2 h3 e2f e3f r02 r13'.split())
normal_reset=collector.reset
holds=[]

def reset(s):
    """Keep RTS asserted before first acquisition. This does not measure temperature."""
    if not holds:
        s.dtr=False
        s.rts=True
        time.sleep(.5)
        s.reset_input_buffer()
        start=time.monotonic()
        time.sleep(120)
        holds.append(dict(seconds=round(time.monotonic()-start,3),received=s.in_waiting))
        print(holds,flush=True)
    normal_reset(s)

if __name__=='__main__':
    collector.PLAN=[(0,'AB'),(0,'AB')]
    collector.reset=reset
    collector.main(*sys.argv[1:],trace_schema=TRACE)
    Path(sys.argv[3]).with_suffix('.hold.json').write_text(json.dumps(holds))
