# SPDX-License-Identifier: AGPL-3.0-or-later
"""Estimate historical projection parity from truncated ages without assigning mixed wins."""
from collections import Counter
import json
from pathlib import Path
import hashlib

SERIES = ('quality','quality_check','anchor','hold','follow','follow_repeat','tracked','power','smooth')

def summary():
    """Only estimate parity when one index fits for all plausible historical slopes."""
    counts = Counter()
    for stem in SERIES:
        series = json.loads(Path(stem+'.json').read_text())
        name = stem.split('_')[0]
        if hashlib.sha256(Path(name+'.bin').read_bytes()).hexdigest()!=series['sha256'].lower():
            raise ValueError('image mismatch')
        c = Counter()
        for r in series['sessions']:
            if r['status']!='complete' or r['mib']['probes40']!=2:
                print(stem,r['index'],'not comparable')
                continue
            m = r['mib']
            subframes=[]
            for k in ('age_ms','probe2_ms'):
                age = m[k]
                j = round((age-68/240)/5)
                # Nominal PSS useful part minus the 150 us lead gives 68000 ticks.
                # Truncation cannot change the inferred index in these short runs.
                for slope in (-30000,30000):
                    ticks = 68000+round(j*1200000*(1+slope*1e-9))
                    if ticks//240000 != age:
                        raise ValueError('ambiguous age')
                subframes.append(5*(j%2))
            c[(*subframes,m['hits40'])]+=1
        counts.update(c)
        print(stem, dict(c))
    print(dict(counts))
    for only5 in (True, False):
        subset = {k:v for k,v in counts.items() if ((k[0]==k[1]==5)==only5)}
        print('only5' if only5 else 'includes0',sum(v for k,v in subset.items() if k[2]==0),
              'without a peak of',sum(subset.values()))

if __name__=='__main__':
    summary()
