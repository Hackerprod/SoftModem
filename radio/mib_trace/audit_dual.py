"""Check the static comparison and nominal and timestamp timing separately."""
from audit_cost import audit, Counter, Path, json, sys
def verify(path):
    wrap=Path(path).stem.endswith('_wrap')
    check=Path(path).stem.endswith('_check')
    if wrap or check:
        raw=json.loads(Path(path).read_text())
        import hashlib
        assert raw['sha256']==hashlib.sha256(Path("dual.bin").read_bytes()).hexdigest()
        rows=[s for s in raw['sessions'] if s['status']=='complete']
        z=Counter()
        for s in rows:
            v,g,f,h,t=s['si'],s['gap'],s['full'],s['hyp'],s['grid']
            arm='NWWNWNNW'[s['index']-1] if check else 'W'
            if check:assert arm==s['arm']
            assert v['si_pairs']<=(36 if arm=='W' else 12)
            assert h['mode']==g['mode']==s['cost']['mode']==int(arm=='W') and s['sched']['plan']==2
            assert not (s['cost']['active'] or s['cost']['stopped'] or t['bad'])
            assert v['si_attempts']==v['timing_ok']<=v['si_cap']<=v['si_pairs']<=36
            assert t['links']==max(0,v['si_pairs']-1)
            assert v['si_crc']==f['status0']==g['ub']+g['ur']
            assert v['grants']==g['g']==v['si_crc']+g['x']
            z.update(dict(attempts=v['si_attempts'],pairs=v['si_pairs'],captures=v['si_cap'],
                grants=v['grants'],g=g['g'],accepted=f['status0'],links=t['links'],skips=t['skips'],work=t['work']))
    else:
        z,rows,_,_=audit(path)
    pair=Path(path).stem.endswith('_pair')
    d=Counter()
    b=Counter()
    lo=[];hi=[];stack=[];worst=[];best=[]
    for s in json.loads(Path(path).read_text())['sessions']:
        if s['status']!='complete':continue
        u,m,t,v,h=s['dual'],s['batch'],s['grid'],s['si'],s['mask']
        n=v['si_attempts']
        assert u['pair']==pair and m['only']==int(not pair)
        assert s['sched']['plan']==2 and s['sched']['probes']==0
        assert not (s['cost']['active'] or s['cost']['stopped'])
        assert u['jobs']==u['joins'] and u['jobs']+u['busy']<=n*2
        assert m['old']+m['new']==t['mask']
        assert (m['ab'],m['ba'])==(((n+1)//2,n//2) if pair else (0,0))
        assert u['one']+u['two']+u['later']==t['links']
        assert u['above']<=u['count']<=t['links'] and u['ready']<=t['links']
        assert t['skips']>=u['two']+2*u['later']
        assert u['count']*u['min']<=u['total']<=u['count']*u['max']
        if u['count']:
            lo.append(u['min']);hi.append(u['max'])
            worst.append(u['worst']);best.append(u['best'])
        if u['jobs']:stack.append(u['stack'])
        d.update(u);b.update(m)
        d['fault']+=n-h['m1_0']+v['si_errors']+s['mib']['errors']+s['full']['errors']+v['sync_error']+t['bad']
    n=z['attempts'];links=z['links']
    passed=(len(rows)==(8 if check else 3 if wrap else 9) and n==z['pairs']==z['captures'] and z['accepted']>0 and
        d['count']==links and d['jobs']==2*n and min(stack,default=0)>=512 and
        not any(b[k] for k in ('d5','d6','err','fallback')) and not d['busy'] and not d['fault'])
    if pair:
        passed &= b['pos']>=50 and 10*b['new']<=9*b['old']
    elif check:
        passed &= all(any(s['full']['status0'] for s in rows if s['arm']==k) for k in 'NW')
    elif wrap:
        passed &= n==108 and links==105 and d['one']+d['two']>=100 and z['skips']<=105
    else:
        passed &= n==108 and links==99 and d['one']+d['two']>=95 and z['skips']<=99
    return dict(ok=passed,resets=len(rows),n=n,up=z['accepted'],grants=z['g'],jobs=d['jobs'],stack=min(stack,default=0),
        old=b['old']/240000/max(1,n),new=b['new']/240000/max(1,n),work=z['work']/240000/max(1,n),
        delta=1-b['new']/b['old'] if b['old'] else None,positive=b['pos'],links=links,
        skips=z['skips'],one=d['one'],two=d['two'],later=d['later'],above=d['above'],
        mean=d['total']/240000/max(1,d['count']),low=min(lo,default=0)/240000,high=max(hi,default=0)/240000,
        ready=d['ready'],worst=min(worst,default=0)/240000,best=max(best,default=0)/240000,
        faults=d['fault'],fallback=b['fallback'],busy=d['busy'],diff=b['d5']+b['d6'])

if __name__=='__main__':
    for name in sys.argv[1:]: print(name,verify(name))
