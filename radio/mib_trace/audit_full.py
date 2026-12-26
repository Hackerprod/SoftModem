"""Validate recorded outcomes against the matching local image, separating gates."""
import sys, json, hashlib, collections
from pathlib import Path

def audit(name, image):
    d=json.loads(Path(name).read_text())
    assert hashlib.sha256(Path(image).read_bytes()).hexdigest()==d['sha256']
    z=collections.Counter()
    print('session check MIB probe attempts grants CRC prefix UPER w1/4/12 by lane')
    for s in d['sessions']:
        if s['status']!='complete':
            print(s['index'],s['status'])
            continue
        m,h,v,t=s['mib'],s['full'],s['si'],s['trace']
        assert s['check'] and m['pbch_slots']<=48
        confirmed=any(r['arm']==1 and r['confirmed']&8 for r in t)
        assert [h[f't{k}'] for k in range(11)]==[48,9,0,0,0,6,9,0,0,0,6]
        n=v['si_attempts']
        if 'mask' in s:
            u=s['mask']
            confirmed=u['confirmed']>0
            for i in range(2):assert sum(u[f'm{i}_{j}'] for j in range(16))==n
            for j in range(4):assert sum(u[f'a{i}{j}'] for i in range(5))==h[f'g{j}']
            assert sum(u[f'b{i}{j}'] for i in range(5) for j in range(4))==v['si_crc']
            z.update(u)
        else:assert len(t)==m['pbch_slots']
        if 'hyp' in s:
            y=s['hyp']
            assert sum(y[f'inferred{i}'] for i in range(4))==n
            for i in (1,2,3):assert y[f'inferred{i}']==u[f'a{i}0']+u[f'a{i}{i}']
            assert sum(y['h'+str(i)] for i in range(6))==h['cmp']
            assert sum(y['h'+str(i)] for i in range(6,10))<=h['cmp']
            assert y['present']<=h['status0']
            z.update(y)
        if n:assert confirmed and m['hits40'] and v['regs'] and v['support50'] and v['support4']
        assert n==v['timing_ok']<=v['si_cap']<=v['si_pairs']<=(36 if s.get('hyp',{}).get('mode') else 12)
        assert sum(h['g'+str(i)] for i in range(1,4))==v['grants']==n-h['g0']
        assert sum(h['status'+str(i)] for i in range(5))==v['si_crc']<=v['grants']
        assert h['cmp']==max(0,h['status0']-1)
        assert 0<=h['tail']<=h['same']<=h['cmp']
        assert n==h['errors']+sum(h[f'p{i}{j}'] for i in range(4) for j in range(4))
        for a in range(2):
            for b,w in enumerate([1,4,12]):
                row=[h[f'w{a}{b}{x}'] for x in range(9)]
                assert row[0]==sum(row[1:6]) and row[0]<=v['si_pairs']//w
            for k in range(1,4):
                assert h[f'w{a}0{k+2}']==sum(h[f'p{k}{x}' if not a else f'p{x}{k}'] for x in range(4))
        z.update(h)
        print(s['index'],int(confirmed),m['hits40'],n,v['grants'],v['si_crc'],v['sib1'],h['status0'],[h[f'w{a}{b}3'] for a in range(2) for b in range(3)])
    print({k:v for k,v in z.items() if v and not k.startswith('t')})
    assert len(d['sessions'])==9 and all(s['status']=='complete' for s in d['sessions'])
if __name__=='__main__':
    for p in sys.argv[2:]:audit(p,sys.argv[1])

