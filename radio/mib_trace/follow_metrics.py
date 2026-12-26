# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audit the matched frozen versus updated series on scheduled denominators."""
from collections import Counter
from statistics import median
import json
from pathlib import Path
import sys
import anchor_metrics
import follow_host
from si_integrity import issues

def select(path):
    integrity=anchor_metrics.series(path,image='follow.bin',host=follow_host)
    ss=json.loads(Path(path).read_text())['sessions']
    net=wins=smaller=0
    steps=Counter()
    for s in ss:
        errors=issues(s)
        if errors:
            print('control issues',s['index'],errors)
            integrity=False
        if s['status']!='complete':
            continue
        hits=[0,0]
        angle=[[],[]]
        for i,(p,j,q,h) in enumerate(zip(s['ph'],s['join'],s['qual'],s['anch'])):
            if i: steps[p['step'] if p['dt']>0 else -1]+=1
            if i<8: continue
            a=h['b']
            if i%2:
                hits[a]+=bool(j['accepted'] or s['join'][i-1]['accepted'])
            if j['trust'] and not q['invalid']:
                angle[a].append(abs(q['angle']))
        net+=hits[1]-hits[0]
        wins+=int(hits[1]>hits[0])
        smaller+=int(all(angle) and median(angle[1])<median(angle[0]))
    print('integrity',integrity,'steps',steps,'net',net,'wins',wins,'absolute phase wins',smaller)
    selected=integrity and steps==Counter({2:760}) and net>=18 and wins>=5 and smaller>=5
    print('selection',selected)
    return selected

if __name__=='__main__':
    sys.exit(0 if select(sys.argv[1]) else 2)
