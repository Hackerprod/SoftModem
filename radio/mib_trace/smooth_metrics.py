# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare paired equalizations without double-counting a decoder decision."""
from collections import Counter
import json
from pathlib import Path
from statistics import median
import sys
from anchor_metrics import series
from si_integrity import issues
import smooth_host

def paired(rows, field='smt', keys=('d0', 'd1', 't01'), warm=8):
    """Report quality of all trusted assignments, independently of their CRC."""
    total = Counter()
    print('reset | paired grants | median A | median B | median (B-A) | joint')
    for r in rows:
        if r['status'] != 'complete' or not r.get('ph'):
            print(r['index'], 'no observations')
            continue
        valid = [i for i in range(warm,len(r['ph'])) if r['join'][i]['trust']]
        samples = [(r['qual'][i], r[field][i]) for i in valid]
        if not samples:
            print(r['index'], 'no grants')
            continue
        a = [median(x[k] for x,y in samples) for k in keys]
        b = [median(y[k] for x,y in samples) for k in keys]
        dif = [median(y[k]-x[k] for x,y in samples) for k in keys]
        signs = [v < 0 if k.startswith('d') else v > 0 for k,v in zip(keys,dif)]
        for k,sg in zip(keys,signs):
            total[k] += int(sg)
        total['joint'] += int(all(signs))
        total['grants'] += len(samples)
        print(r['index'], len(samples), a,b,dif,all(signs))
    print('paired', dict(total))
    return total

def compare(path, host=smooth_host, image='smooth.bin', field='smt', warm=8,
            keys=('d0','d1','t01')):
    """Apply the reset and timing requirements independently of the quality vote."""
    ok = series(path,image=image,host=host,treatment=field,warm=warm)
    rows = json.loads(Path(path).read_text())['sessions']
    t = paired(rows, field, keys, warm)
    steps = Counter()
    hits = [0,0]
    wins = 0
    for r in rows:
        errors = issues(r)
        if errors:
            print('issue',r['index'],errors)
            ok = False
        if r['status']!='complete':
            continue
        steps.update(p['step'] if p['dt']>0 else -1 for p in r['ph'][1:])
        local = [0,0]
        for i in range(warm,len(r['ph']),2):
            arm = r[field][i]['b']
            local[arm] += int(any(j['accepted'] for j in r['join'][i:i+2]))
        for i,h in enumerate(local):
            hits[i] += h
        wins += int(local[1]>local[0])
    selected = (ok and steps==Counter({2:760}) and hits[1]-hits[0]>=18
                and wins>=5 and t['joint']>=5)
    print('integrity',ok,'steps',dict(steps),'hits /176',hits,'net',hits[1]-hits[0],
          'session wins',wins,'selected',selected)
    return selected

if __name__ == '__main__':
    sys.exit(0 if compare(sys.argv[1]) else 2)
