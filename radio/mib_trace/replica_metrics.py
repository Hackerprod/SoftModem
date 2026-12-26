# SPDX-License-Identifier: AGPL-3.0-or-later
"""Analyze sign and energy agreement separately from physical decoding."""
from collections import Counter, defaultdict
from fractions import Fraction
import json
from itertools import product
from pathlib import Path
from statistics import median
import sys
import replica_host
from probe_metrics import assess
from smooth_metrics import compare

def concordance(p,tag):
    """Keep the exact nonzero denominator until after the paired comparison."""
    return (p['r'+tag],p['e'+tag],Fraction(p['d'+tag],p['n']-p['z'+tag]))

def audit(path):
    """A diagnostic loss can invalidate measurement without erasing a real decode."""
    control = assess(path,replica_host)
    selected = compare(path,host=replica_host,image='replica.bin')
    from si_integrity import issues
    data = json.loads(Path(path).read_text())
    totals = Counter()
    steps = Counter()
    geometry = Counter()
    pooled = []
    groups = [[],[]]
    good = control
    print('reset paired | delta rho energy disagreement | joint | first neg pos pairs AUC')
    for ix,r in enumerate(data['sessions']):
        if r['status']!='complete' or not r.get('ph'):
            good = False
            print(ix+1,'missing')
            continue
        replica_host.validate(r,ix)
        if issues(r):
            good = False
            print('issues',ix+1,issues(r))
        observations = []
        first = defaultdict(lambda: [[],[]])
        steps.update(p['step'] if p['dt']>0 else -1 for p in r['ph'][1:])
        for i,(ph,j,z,q,b) in enumerate(zip(r['ph'],r['join'],r['rep'],r['qual'],r['smt'])):
            if not ph['grant']:
                continue
            totals['grants']+=1
            if z['err'] or not j['trust']:
                good = False
                totals['error '+str(z['err'])] += 1
                continue
            geometry[(q['k'],q['n0']+q['n1'],z['n'])]+=1
            totals['valid']+=1
            if i<replica_host.CALIBRATION:
                continue
            a1,b1 = (concordance(z,tag) for tag in ('a','b'))
            observations.append((a1,b1))
            pooled.append((a1,b1))
            for tag in ('a','b'):
                totals['zeros '+tag]+=z['z'+tag]
                totals['opposite '+tag]+=z['d'+tag]
            totals['pairs']+=z['n']
            if i%2==0:
                if j['used']:
                    raise ValueError('unexpected combination')
                key=(b['b'],ph['phase'],ph['rv'],q['rb'],q['nr'],q['k'],q['cfi'])
                first[key][j['accepted']].append((a1,b1)[b['b']][0])
        if not observations:
            print(ix+1,'no postcalibration data')
            continue
        dif=[median(b[i]-a[i] for a,b in observations) for i in range(3)]
        joint=dif[0]>0 and dif[1]<0 and dif[2]<0
        totals['joint']+=joint
        neg=pos=score=pairs=0
        for failed,passed in first.values():
            if not failed or not passed:
                continue
            neg+=len(failed)
            pos+=len(passed)
            groups[0].extend(failed)
            groups[1].extend(passed)
            for high,low in product(passed,failed):
                pairs+=1
                score+=int(high>low)*2+int(high==low)
        totals.update(neg=neg,pos=pos,comparisons=pairs,auc=int(pairs>0 and score*5>=6*pairs))
        print(ix+1,len(observations),*[round(float(x),6) for x in dif],joint,neg,pos,pairs,round(score/(2*pairs),4) if pairs else None)
    print('totals',dict(totals),'geometry',dict(geometry))
    for i in (0,1):
        print('A/B'[i*2],*[round(float(median(p[i][k] for p in pooled)),6) for k in range(3)] if pooled else ['-'],
              'matched first',('negative','positive')[i],'median rho',median(groups[i]) if groups[i] else None)
    integrity = good and steps==Counter({2:760})
    print('steps',dict(steps),'integrity and timing',integrity,'joint diagnostic',integrity and totals['joint']>=5,
          'first diagnostic',integrity and totals['auc']>=5,'smooth criterion separately',control and selected)
    return integrity and min(totals['joint'],totals['auc'])>=5

if __name__=='__main__':
    sys.exit(0 if audit(sys.argv[1]) else 2)
