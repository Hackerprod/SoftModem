# SPDX-License-Identifier: AGPL-3.0-or-later
"""Descriptive comparison of sessions. No tuning on these observations."""
import math
from collections import Counter, defaultdict
from itertools import combinations
from statistics import median
import sys
from quality_metrics import KEYS, load, quality_host

names = KEYS + ('abs_angle', 'late_minus_early', 'f_diff')
def values(q):
    return tuple(q[k] for k in KEYS)+(abs(q['angle']), q['d1']-q['d0'],q['f23']-q['f01'])

def center(rows):
    return tuple(median(v) for v in zip(*rows))

def ordinal(rows):
    """Kendall tau-b across session medians. Ties on either side count."""
    xs,ys,s=0,0,0
    for (x,y),(u,v) in combinations(rows,2):
        z = (x-u)*(y-v)
        s += (z>0)-(z<0)
        xs += x!=u
        ys += y!=v
    return round(s/math.sqrt(xs*ys),3) if xs and ys else None

def describe(paths):
    total = []
    by = defaultdict(list)
    grants = Counter()
    for path in paths:
        print(path, 'session: grants strict single-first/attempts strict-sums/used |',*names)
        for i,s in enumerate(load(path)):
            if s['status']!='complete':
                print(i+1,s['status'])
                continue
            quality_host.validate(s,i)
            rows = [(p,j,q) for p,j,q in zip(s['ph'],s['join'],s['qual'])
                    if j['trust'] and p['grant'] and not q['invalid']]
            if not rows:
                print(i+1,'no measured assignments')
                continue
            grants.update((q['rb'],q['nr'],q['cfi'],q['k']) for p,j,q in rows)
            counts = sum(j['accepted'] for p,j,q in rows)
            first = [j['accepted'] for p,j,q in rows if p['i']%2==0]
            sums = [j['accepted'] for p,j,q in rows if j['used']]
            summary = center(values(q) for p,j,q in rows)
            print(i+1, len(rows),counts, f'{sum(first)}/{len(first)}',f'{sum(sums)}/{len(sums)}','|',*summary)
            total.append((counts,summary))
            by['some' if counts else 'zero'].append(summary)
            by['first_ok' if sum(first) else 'first_none'].append(summary)
    print('geometry',dict(grants))
    print('median across sessions (equal weight):')
    for key in ('some','zero','first_ok','first_none'):
        print(key,len(by[key]),*center(by[key]))
    print('tau-b descriptive vs valid count',*[ordinal([(n,v[k]) for n,v in total]) for k in range(len(names))])

if __name__=='__main__':
    quality_host.configure()
    describe(sys.argv[1:])
