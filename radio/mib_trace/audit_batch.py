"""Check complete mask pairs including the negative control on every attempt."""
from audit_cost import audit,Counter,Path,json,sys

def compare(name):
    z,rows,_,_=audit(name)
    only=Path(name).stem.startswith('batch_only')
    b=Counter()
    for s in json.loads(Path(name).read_text())['sessions']:
        if s['status']!='complete':continue
        u,v,m,t=s['batch'],s['si'],s['mask'],s['grid']
        n=v['si_attempts']
        assert min(u.values())>=0 and u['only']==int(only)
        assert t['mask']==u['old']+u['new']
        assert u['pos']<=n and bool(u['new'])==bool(n)
        if only:assert not(u['old'] or u['ab'] or u['ba'])
        else:assert u['ab']==(n+1)//2 and u['ba']==n//2 and bool(u['old'])==bool(n)
        assert m['m1_0']<=n
        b.update(u)
        b['negative_hits']+=n-m['m1_0']
    ratio=1-b['new']/max(1,b['old']) if not only else None
    ok=not only and len(rows)==9 and ratio>=.10 and b['pos']>=50 and not any(
        b[k] for k in ('d5','d6','fallback','err','negative_hits'))
    return z,b,ratio,ok

if __name__=='__main__':
    for n in sys.argv[1:]:
        z,b,r,ok=compare(n)
        print(n,dict(b),r,ok,{k:z[k] for k in ('attempts','links','skips','accepted','uper','rescues','g','x')})
