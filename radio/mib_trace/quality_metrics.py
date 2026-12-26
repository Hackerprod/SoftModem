# SPDX-License-Identifier: AGPL-3.0-or-later
"""Analyze matched physical SI measurements with the frozen quality protocol."""
import collections as co
import hashlib
from itertools import product
import json
from pathlib import Path
import statistics as st
import sys
import quality_host

KEYS = ('d0', 'd1', 'f01', 'f23', 't01')
def require(value, reason):
    if not value:
        raise ValueError(reason)

def medians(rows):
    """Include all usable measurements in descriptive summaries only."""
    if not rows:
        return '-'
    return ' '.join('%g' % st.median(q[k] for q in rows) for k in KEYS + ('angle',))

def auc(groups):
    """One vote per positive-negative pair within exact strata, half for ties."""
    matched = 0
    pairs = 0
    both = [[], []]
    score = [0]*len(KEYS)
    for neg, pos in groups.values():
        if not (neg and pos):
            continue
        matched += 1
        both[0].extend(neg)
        both[1].extend(pos)
        for p, n in product(pos, neg):
            pairs += 1
            for i, key in enumerate(KEYS):
                delta = (p[key]-n[key]) * (-1 if i<2 else 1)
                score[i] += 2 if delta>0 else int(delta==0)
    return matched, pairs, both, [s/(2*pairs) if pairs else None for s in score]

def load(path):
    """Check image correspondence before comparing any trials."""
    data = json.loads(Path(path).read_text())
    sha = hashlib.sha256(Path('quality.bin').read_bytes()).hexdigest()
    require(sha == data['sha256'].lower(), 'image mismatch')
    require(data['order']=='23232323', 'design mismatch')
    return data['sessions']

def report(path):
    sessions = load(path)
    print(path, 'AUC and median order:', *KEYS, 'then phase in mrad for medians')
    votes = co.Counter()
    totals = co.Counter()
    categories = co.defaultdict(list)
    timing = co.defaultdict(list)
    failures = 0
    print('reset | rows grants measured | strict all | first matched (valid fail strata pairs) | AUC | overall medians')
    for index, s in enumerate(sessions):
        if s['status'] != 'complete':
            print(index+1, s['status'])
            failures += 1
            continue
        quality_host.validate(s, index)
        group = co.defaultdict(lambda:[[],[]])
        observations = []
        counts = co.Counter()
        for i, (p, j, q) in enumerate(zip(s['ph'],s['join'],s['qual'])):
            if i:
                target = (3 if p['arm'] else 5) if i in (24,72) else 2
                require(p['step']>=target and (p['step']-target)%4==0,'step')
                counts['late'] += p['step']!=target
                if p['dt']:
                    timing[target].append(p['dt']/(1000*s['grid']['mhz']))
            counts.update(dict(rows=1,cap=p['ok'],grant=p['grant'],crc=p['crc'],
                               strict=j['accepted'],veto=p['veto'],bad=q['invalid'],
                               trust=j['trust'],used=j['used']))
            kind = 'first' if not i%2 else ('sum' if j['used'] else 'second')
            counts[kind+'_all'] += 1
            counts[kind+'_grants'] += p['grant']
            counts[kind+'_strict'] += j['accepted']
            if not p['grant'] or not j['trust'] or q['invalid']:
                continue
            require(p['phase'] in (0,2,4,6) and (0,2,3,1)[p['phase']//2]==p['rv'], 'phase/RV')
            require(q['n0']+q['n1']>0 and q['nr']>0,'missing measurement')
            counts['usable'] += 1
            observations.append(q)
            a = j['accepted']
            categories[(kind,a)].append(q)
            if kind=='first':
                geometry = (p['phase'],p['rv'],q['rb'],q['nr'],q['cfi'],q['k'])
                group[geometry][a].append(q)
            if kind=='sum':
                prev = s['qual'][i-1]
                if not prev['invalid'] and s['join'][i-1]['trust']:
                    categories[('prior_of_sum',a)].append(prev)
        totals.update(counts)
        ng,np,both,metrics = auc(group)
        for key,v in zip(KEYS,metrics):
            if v is not None:
                votes[key] += v>=.60
        for a, rows in enumerate(both):
            categories[('matched',a)].extend(rows)
        print(index+1,'|',len(s['ph']), counts['grant'],counts['usable'],'|',counts['strict'],'|',
              len(both[1]),len(both[0]),ng,np,'|',*('-' if x is None else '%.3f'%x for x in metrics),
              '|',medians(observations))
    print('n resets meeting AUC threshold', *(votes[k] for k in KEYS))
    for key,rows in sorted(categories.items()):
        print(*key,len(rows),medians(rows))
    print(dict(totals))
    for k,v in sorted(timing.items()):
        print('steps',k,len(v),'range ms',min(v),max(v))
    return len(sessions)==8 and not failures and not totals['veto']

if __name__=='__main__':
    quality_host.configure()
    sys.exit(0 if all(report(p) for p in sys.argv[1:]) else 1)
