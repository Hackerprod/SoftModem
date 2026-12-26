"""Reconcile fixed-frequency timings by session, order and matched grants."""
from pathlib import Path
from collections import Counter
import hashlib,json

import sys
name=sys.argv[1] if len(sys.argv)>1 else "broadcast_grid"
p=Path(name+"_live.json")
d=json.loads(p.read_text())
assert d['sha256']==hashlib.sha256(Path(name+'.bin').read_bytes()).hexdigest()
def vector(g,diff,order,k):
    return [sum(g[f'p{j}{o}{k}{i}'] for j in diff for o in order) for i in range(4)]
def branches(v):
    return v[1]+v[3], v[2]+v[3]
both=range(2)
z=Counter()
for s in d['sessions']:
    if s['status']!='complete':
        print(s['index'],s['status'])
        continue
    m,v,g=s['mib'],s['si'],s['grid']
    t=s['trace']
    n=v['timing_ok']
    assert m['pbch_slots']==len(t) and n<=v['si_cap']<=v['si_pairs']<=12
    if n: assert m['hits40'] and v['regs'] and any(r['arm'] and r['confirmed']&8 for r in t)
    a,b,c=[vector(g,both,both,k) for k in range(3)]
    assert sum(a)==sum(b)==sum(c)==n
    for j in both:
        assert sum(g[f'c{j}{i}'] for i in range(4))==n
        assert n-g[f'c{j}0']==branches(a)[j]
        assert sum(g[f'r{j}{i}'] for i in range(3))==branches(c)[j]
        assert g[f'votes{j}']==sum(g[f'w{j}0{i}'] for i in [3,4,5])
        for k,w in enumerate([1,4,12]):
            assert sum(g[f'w{j}{k}{i}'] for i in range(1,6))==g[f'w{j}{k}0']<=n//w
    print(s['index'],m['hits40'],n,branches(a),branches(b),branches(c),[g[f'w{j}23'] for j in both])
    if name=='broadcast_reverse':
        q=s['cmp']
        assert q['d10']==c[3] and q['d00']==g['r11']+g['r12']
        assert q['d02']==g['r11'] and q['repeated']<=q['later']<=q['d00']
        print('cmp',s['index'],list(q.values()))
        z.update(q)
    z.update(g)
for diff in both:
    for order in both:print(diff,order,[vector(z,[diff],[order],k) for k in range(3)])
print({k:v for k,v in z.items() if v and not k.startswith('p')})
assert len(d['sessions'])==9 and all(s['status']=='complete' for s in d['sessions'])
