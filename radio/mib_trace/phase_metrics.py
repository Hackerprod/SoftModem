"""Recompute continuity, per-phase rates and fine timing on board counters."""
import json
import sys
from collections import Counter
from itertools import groupby, accumulate
from statistics import median


def totals(rows):
    """Keep attempted slots, assignment and payload success separate."""
    return [len(rows)] + [sum(x[k] for x in rows) for k in ('ok','work','grant','crc','uper','veto')]


def review(path):
    """Do not connect time across missing timestamps or across restarts."""
    doc = json.load(open(path, encoding='utf8'))
    allrows = []
    wins = Counter()
    for s in doc['sessions']:
        rows = s['ph']
        n = 32 if s['mode'] < 2 else 96
        if s['status'] != 'complete' or not rows:
            print(s['index'],s['status'],'missing',n)
            continue
        mhz = s['grid']['mhz']
        by_arm = [sum(x['uper'] for x in rows if x['arm']==a) for a in (0,1)]
        wins['A' if by_arm[0]>by_arm[1] else 'B' if by_arm[1]>by_arm[0] else '='] += 1
        t = list(accumulate(x['dt'] for x in rows))
        valid = [t[i] for i,x in enumerate(rows) if x['uper']]
        bits = ''.join(str(x['uper']) for x in rows)
        longest = max(map(len,bits.split('1')))
        blocks = [bits[j:j+8].count('1') for j in range(0,len(bits),8)]
        print(s['index'],s['mode'],s['status'],by_arm,'blocks',blocks,'longest',longest)
        if len(rows)==n and all(x['dt']>0 for x in rows[1:]) and valid:
            gaps = [b-a for a,b in zip(valid,valid[1:])]
            print('ms span first last_tail max_between',*[round(z/(1000*mhz),4) for z in (t[-1],valid[0],t[-1]-valid[-1],max(gaps,default=0))])
        for i,x in enumerate(rows):
            x['transition'] = int(i>0 and rows[i-1]['arm']!=x['arm'])
            x['after'] = 'first' if not i else 'change' if x['transition'] else 'same'
            if x['phase']>=0 and (x['phase']%2 or x['phase']//2%2!=x['arm']):
                raise ValueError('phase mismatch')
        allrows.extend(rows)
    print('wins',dict(wins),'N ok work grant crc uper veto',totals(allrows))
    for key in ('arm','phase','rv','lock','after'):
        for val in sorted(set(x[key] for x in allrows)):
            part=[x for x in allrows if x[key]==val]
            print(key,val,totals(part))
    print('steps',Counter(x['step'] for x in allrows))
    print('phase/rv',Counter((x['phase'],x['rv']) for x in allrows if x['grant']))
    for ok in (0,1):
        for k in ('cp','offset'):
            v=[x[k] for x in allrows if x['work'] and x['uper']==ok]
            if v:
                print('uper',ok,k,min(v),median(v),max(v))


if __name__=='__main__':
    for name in sys.argv[1:]:
        review(name)
