"""Recompute passive board measurements. Requires only Python 3."""
from pathlib import Path
from collections import defaultdict
import json
import re
from statistics import median

def records(t,tag):
    """Preserve missing records as missing, including dropped opportunities."""
    for line in t["out"].splitlines():
        if line.startswith(tag+" "):
            yield dict(re.findall(r"(\w+)=(\S+)",line))

def slope(points):
    """Median signed pair slope in microseconds per second, minimum span 1 s."""
    rates = [(b-y)/240*1000/(a-x) for i,(x,y) in enumerate(points)
             for a,b in points[i+1:] if a-x>=1000]
    return round(median(rates),4) if rates else None

def read(name):
    return json.loads(Path(__file__).with_name(name).read_text())['tests']

def summarize(trials):
    """Separate physical scheduling from the choice of start on an existing buffer."""
    totals=defaultdict(lambda:[0]*7)
    for index,t in enumerate(trials,1):
        if t['exit'] or 'END errors=0' not in t['out']:
            print('Invalid execution',index)
            continue
        p=next(records(t,'PAIR'))
        if p['acquired']=='0':
            continue
        print(index,t['cmd'],p['bursts'],'late',list(records(t,'LATE')))
        for r in records(t,'ARM'):
            key=(int(p['ppb']),)
            key+=tuple(int(r[k]) for k in ('sec','cap','pred'))
            dec,reject,valid,inter,neg,confirmed,errors,crc,rb,ports=(
                int(r[k]) for k in ('dec','reject','valid','inter','neg','confirmed','errors','crc','rb','ports'))
            good=(confirmed==1 and inter>=1 and neg==0 and errors==0 and crc>=valid>=2
                  and rb in (6,15,25,50,75,100) and ports in (1,2,4))
            for i,n in enumerate((1,dec,reject,valid,good,neg,errors)):
                totals[key][i]+=n
    print('ppb sec cap pred | windows decoded rejected valid confirmed negatives errors')
    for key,val in sorted(totals.items()):
        print(*key,'|',*val)

if __name__=='__main__':
    for t in read('drift.json') + read('calibration.json') + read('post_drift.json'):
        points=[(int(r['ms']),int(r['cycles'])) for r in records(t,'LAG')
                if int(r['edge'])>0 and float(r['metric'])>=0.25 and float(r['metric'])>float(r['ctrl'])]
        refs=[(int(r['age']),int(r['origin'])) for r in records(t,'REF')]
        print(t['cmd'],len(points),slope(points),len(refs),slope(refs))
    summarize(read('pair_trials.json') + read('reverse.json'))
    summarize(read('hold_trials.json'))
