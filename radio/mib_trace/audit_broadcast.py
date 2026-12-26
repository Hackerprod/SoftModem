"""Reconcile physical public broadcast sessions, without recovering any fields."""
from pathlib import Path
import hashlib, json, sys

def audit(name):
    d=json.loads(Path(name+'_live.json').read_text())
    assert d['sha256']==hashlib.sha256(Path(name+'.bin').read_bytes()).hexdigest()
    assert len(d['sessions'])==(9 if name=='broadcast_contrast' else 4)
    for s in d['sessions']:
        assert s['status']=='complete' and s['check']
        m,t,v=s['mib'],s['trace'],s['si']
        assert len(t)==m['pbch_slots']<=48
        assert sum(r['try'].bit_count() for r in t)==m['attempts']
        assert sum(r['valid'].bit_count() for r in t)==m['valid']
        assert all(r['arm']==i%2 and r['k']==i//2 for i,r in enumerate(t))
        confirmed=sum(bool(r['confirmed']&8) for r in t if r['arm'])
        if v['si_pairs']:
            assert confirmed and m['hits40'] and v['support50'] and v['support4'] and v['regs']
        limit=36 if name.startswith('broadcast_windows') else 12
        assert v['sib1']<=v['si_crc']<=v['grants']<=v['si_attempts']<=v['si_cap']<=v['si_pairs']<=limit
        print(s['index'],confirmed,m['hits40'],*[v[k] for k in 'si_pairs si_cap si_attempts si_retry grants si_crc sib1 synced p_synced si_errors'.split()])
        if name=='broadcast':continue
        if name=='broadcast_contrast':
            a=s['alt']
            assert sum(a[k] for k in ['missing','equal','diff'])==v['si_attempts']
            assert all(sum(a[f'a{i}{j}'] for j in range(4))==a['diff'] for i in range(3))
        if limit==36 or name=='broadcast_contrast':
            w=s['win']
            for i,n in enumerate((1,4,12)):
                row=[w[f'w{i}{j}'] for j in range(9)]
                assert sum(row[1:6])==row[0]<=v['si_pairs']//n
                print('window',n,row)
            assert w['w00']+w['bad']<=v['si_attempts']
        p=s['pair']
        assert p['first']+p['equal']+p['different']==v['sib1']
        print('compare',p['first'],p['equal'],p['different'])
        for stage in range(4):
            n=0
            for r in range(2):
                vector=lambda a,b:[p[f'{a}{r}{stage}{i}'] for i in range(b)]
                h,c=vector('p',6),vector('c',4)
                assert sum(h)==sum(c)
                if stage: assert c[0]==0 and h[5]==0
                else: assert sum(h)==v['si_retry' if r else 'si_attempts']
                if sum(h) and stage!=2: print(stage,r,h,c)
                n+=sum(h)
            if stage==1: assert v['grants']<=n<=v['grants']+v['si_retry']
            if stage>=2: assert n==v['si_crc' if stage==2 else 'sib1']
if __name__=='__main__':
    for name in sys.argv[1:]:audit(name)
