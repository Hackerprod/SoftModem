"""Measure the preregistered pairing outcome, without filtering on grants."""
import json
import hashlib
from collections import Counter
from pathlib import Path
import sys
import crossmix_host
crossmix_host.configure()

data = json.loads(Path(sys.argv[1]).read_text())
assert data['order']=='23232323' and data['sha256'].lower()==hashlib.sha256(Path('crossmix.bin').read_bytes()).hexdigest()
totals = [Counter(),Counter()]
wins = Counter()
steps = Counter()
timing = {}
for n,s in enumerate(data['sessions']):
    if s['status']!='complete':
        print(n+1,s['status'])
        continue
    crossmix_host.validate(s,n)
    assert s['mode']==2+n%2 and not s['inv']
    ph,js = s['ph'],s['join']
    assert len(ph)==len(js) and len(ph) in (0,96)
    arms = [Counter(),Counter()]
    for i in range(0,96,2):
        a = (n%2) ^ int(24<=i<72)
        arm = arms[a]
        arm['planned'] += 1
        pair = js[i:i+2]
        hit = int(any(j['accepted'] for j in pair))
        arm['hit'] += hit
        arm['post'] += hit if i in (24,72) else 0
        arm['observed'] += len(pair)==2
        for p,j in zip(ph[i:i+2],pair):
            k = p['i']
            assert p['arm']==a and j['mix']==1
            arm.update(dict(captured=p['ok'],grant=p['grant'],veto=p['veto'],used=j['used'],accepted=j['accepted'],summed=j['used']*j['accepted']))
            if k:
                target = (3 if a else 5) if k in (24,72) else 2
                assert p['step']>=target and (p['step']-target)%4==0
                steps[target,p['step']] += 1
                timing.setdefault(target,[]).append(p['dt']/(1000*s['grid']['mhz']))
    x,y = (a['hit'] for a in arms)
    wins['A' if x>y else 'B' if y>x else '='] += 1
    for a,t in zip(arms,totals):
        t.update(a)
    print(n+1,len(ph),x,y,[(a['used'],a['summed'],a['post']) for a in arms])
print(totals,wins,steps)
for k,v in timing.items():
    print(k,min(v),max(v))


# Descriptive uninterrupted segments, never count the switches as 40 ms.
for s in data['sessions']:
    if s['status']!='complete' or len(s['ph'])!=96:
        continue
    parts = []
    for a,b in [(0,24),(24,72),(72,96)]:
        rows = s['ph'][a:b]
        bits = ''.join(str(j['accepted']) for j in s['join'][a:b])
        times = [p['dt']/(1000*s['grid']['mhz']) for p in rows[1:]]
        uninterrupted = all(p["step"]==2 and p["dt"]>0 for p in rows[1:])
        parts.append((rows[0]['arm'],bits.count('1'),max(map(len,bits.split('1'))),
                      sum('1' in bits[k:k+8] for k in range(len(bits)-7)),
                      round(sum(times),3),uninterrupted))
    print('segments',s['index'],parts)
