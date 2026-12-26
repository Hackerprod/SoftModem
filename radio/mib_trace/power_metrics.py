# SPDX-License-Identifier: AGPL-3.0-or-later
"""Evaluate a preassigned physical intervention over a common pilot tracker."""
from collections import Counter
import json
from pathlib import Path
import sys
import anchor_metrics
import power_host
from si_integrity import issues

def compare(path,host=power_host,image='power.bin',field='pwr',warm=8):
    integrity=anchor_metrics.series(path,image=image,host=host,treatment=field,warm=warm)
    ss=json.loads(Path(path).read_text())['sessions']
    steps=Counter()
    arms=[Counter(),Counter(),Counter()]
    wins=Counter()
    for s in ss:
        errors=issues(s)
        if errors:
            print('integrity issues',s['index'],errors)
            integrity=False
        if s['status']!='complete':
            continue
        hits=[0,0]
        for i,(p,j,q,z) in enumerate(zip(s['ph'],s['join'],s['qual'],s[field])):
            if i: steps[p['step'] if p['dt']>0 else -1]+=1
            a=z['b'] if i>=warm else 2
            c=arms[a]
            if p['grant'] and (q['invalid'] or z['err'] or z['applied']!=z['b']):
                integrity=False
            for key in ('bits','clip','zero','err','applied'):
                c[key]+=z[key]
            if i%2 and i>=warm:
                hits[a]+=int(j['accepted'] or s['join'][i-1]['accepted'])
        wins['B' if hits[1]>hits[0] else 'A' if hits[0]>hits[1] else 'tie']+=1
        wins['net']+=hits[1]-hits[0]
    print('integrity',integrity,'steps',steps,'outcomes',dict(wins))
    for label,c in zip(('A','B','cal'),arms):
        print(label,dict(c), 'zero/clip %',*[round(100*c[k]/c['bits'],4) if c['bits'] else None for k in ('zero','clip')])
    selected=integrity and steps==Counter({2:760}) and wins['net']>=18 and wins['B']>=5
    print('selection',selected)
    return selected

if __name__=='__main__':
    sys.exit(0 if compare(sys.argv[1]) else 2)
