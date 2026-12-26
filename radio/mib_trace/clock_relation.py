"""Calculate relative carrier change implied by the timing of accepted references."""
from front_clock import timing
import json,sys
from pathlib import Path

def compare(path):
    for i,s in enumerate(json.loads(Path(path).read_text())['sessions']):
        if s['status']!='complete':continue
        t=[r for r in s['trace'] if r['arm']==1]
        w=[timing(t[k:k+60]) for k in range(0,360,60)]
        if None in w:
            print(path,i+1,'insufficient')
            continue
        mhz=2165+s['tune_offset']/1000
        # Anchor both to first window; this is not a live or independent predictor.
        expected=[-mhz*(v[1]-w[0][1]) for v in w]
        observed=[v[2]-w[0][2] for v in w]
        print(path,i+1,round(expected[-1]),round(observed[-1]),round(max(abs(a-b) for a,b in zip(expected,observed))))
if __name__=='__main__':
    for p in sys.argv[1:]:compare(p)
