"""Audit lead crossover without imputing timing from unacquired slots."""
import json
from collections import Counter
from pathlib import Path
from statistics import median
from phase_host import validate, require

LEAD = (8,20,20,8,20,8,8,20)


def report(path):
    """Check command balance, realized lead, CP coverage and nominal schedule."""
    data = json.loads(Path(path).read_text())
    counts = Counter()
    wins = Counter()
    positions = Counter()
    rv = Counter()
    timing = {8: [],20: []}
    grid = []
    elapsed = []
    for j,s in enumerate(data['sessions']):
        rows = s['ph']
        require(s['index']==j+1 and s['mode']==2+j%2, 'mode')
        if s['status']!='complete':
            print(j+1,s['status'])
            continue
        validate(s)
        hits = Counter()
        pattern = []
        for i,r in enumerate(rows):
            lead = LEAD[i%8]
            if j in range(2,6):
                lead = 28-lead
            for k in ('ok','work','grant','crc','uper','veto','lock'):
                counts[lead,k] += r[k]
            if r['ok']:
                us = r['offset']/s['grid']['mhz']
                timing[lead].append(us)
                require(abs(us-lead)<2, 'lead mismatch')
            if r['work']:
                cp = int(r['offset']*15.36/s['grid']['mhz']+0.5)+r['cp']
                counts[lead,'edges'] += not 0<=cp<=364
                positions[lead,r['phase']] += 1
            if r['grant']:
                rv[lead,r['rv']] += 1
            hits[lead]+=r['uper']
            pattern.append(str(r['uper']))
            if r['dt']:
                elapsed.append(r['dt']/240000)
                grid.append((r['dt']+r['offset']-rows[i-1]['offset'])/240000)
        if hits[8]!=hits[20]:
            wins[8 if hits[8]>hits[20] else 20]+=1
        bits=''.join(pattern)
        print(j+1,len(rows),'hits',hits[8],hits[20],'longest',max(map(len,bits.split('1'))),
              'blocks',[bits[i:i+8].count('1') for i in range(0,len(bits),8)])
    print('wins',dict(wins))
    for lead in timing:
        print(lead, {k:n for (a,k),n in counts.items() if a==lead})
    print('positions',dict(positions),'rv',dict(rv))
    for k,v in [*timing.items(),('dtMs',elapsed),('gridMs',grid)]:
        if v:
            print(k,len(v),min(v),median(v),max(v))


if __name__=='__main__':
    import sys
    report(sys.argv[1])
