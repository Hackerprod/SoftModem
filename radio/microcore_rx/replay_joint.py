"""Independently replay the filters against the chronological ESP32-S3 log."""
import math
from statistics import median
import sys
from pathlib import Path
from analyze_adapt import rows

def replay(text):
    state=next(rows(text,'FILTER'))
    slow=fast=cascade=float(state['init'])
    phase=feedback=0.
    last=0.
    history=[]
    observations={r['sec']:r for r in rows(text,'REF') if r['status']=='ok'}
    checked=0
    for line in text.splitlines():
        if line.startswith('CFO '):
            c=next(rows(line,'CFO'))
            ref=observations[c['sec']]
            t=float(ref['age'])
            z=float(c['hz'])
            assert int(c['kept'])==int(t>last and abs(z)<=7500)
            if c['kept']=='0':
                continue
            history.append(z)
            if abs(z-slow)>400:
                slow+=(z-slow)*.05
            if len(history)>=3:
                fast+=(median(history[-3:])-fast)*(1-math.exp(-(t-last)/5))
            phase+=(float(c['post'])-phase)*.1
            error=z-cascade
            if len(history)==1 or abs(error)<7000:
                feedback=error if len(history)==1 else feedback+(error-feedback)*.05
                if abs(feedback)>400:
                    cascade+=feedback*.05
            last=t
        if line.startswith('FILTER '):
            s=next(rows(line,'FILTER'))
            assert int(s['count'])==len(history)
            for name,value in [('slow',slow),('fast',fast),('filtered',cascade),('phase',phase)]:
                # The log rounds measured ages to milliseconds and Hz to 4 decimal places.
                assert abs(float(s[name])-value)<(.0001 if name=='phase' else .02),(s,name,value)
            checked+=1
    assert checked==36 and history
    return checked,len(history)

if __name__=='__main__':
    for arg in sys.argv[1:]:
        print(arg,replay(Path(arg).read_text(encoding='utf-8-sig')))
