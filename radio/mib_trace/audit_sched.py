"""Check every attempt and keep non-SI resets in the denominators."""
from audit_cost import audit,Path,json,Counter,sys
from statistics import median

def evaluate(path):
    z,rows,_,_=audit(path)
    suffix=Path(path).stem.split('_')[-1]
    pair=suffix=='pair'
    by={}
    for s in json.loads(Path(path).read_text())['sessions']:
        if s['status']!='complete': continue
        v,t,h,b,q,f=s['si'],s['grid'],s['hyp'],s['batch'],s['sched'],s['full']
        plan=1 if pair else 2*((s['index']-1+(suffix=='b'))%2)
        assert s['plan']==q['plan']==plan and min(q.values())>=0
        n=v['si_attempts']
        assert q['probes']==(0 if plan==2 else n)
        assert q['pairs']==(n if pair else 0)
        if plan==2:assert not (q['pss'] or q['crs'])
        assert b['only']==1 and b['new']==t['mask'] and not b['old']
        x=by.setdefault(plan,dict(total=Counter(),rates=[]))
        c=x['total']
        c.update(q)
        c.update(dict(resets=1,attempts=n,links=t['links'],skips=t['skips'],work=t['work'],
            accepted=f['status0'],g=v['grants'],pos=b['pos'],cf=h['inferred1'],
            bad=t['bad']+b['err']+b['fallback']+f['errors']+s['mib']['errors']+
                v['si_errors']+v['sync_error']+n-s['mask']['m1_0']+q['errors']+q['diff']))
        if v['si_pairs']:
            if not (n==v['si_pairs']==v['si_cap']==v['timing_ok']==12 and t['links']==11):c['bad']+=1
            if t['links']:x['rates'].append(t['skips']/t['links'])
    passed=len(rows)==9
    for k,x in by.items():
        c=x['total']
        x['rate']=c['skips']/max(1,c['links'])
        x['median']=median(x['rates']) if x['rates'] else None
        passed &= not c['bad'] and c['accepted']>0 and c['pos']>0
        if pair:passed &= c['pairs']>=50 and c['valid']==c['accepted']
        else:passed &= len(x['rates'])>=3
    if not pair:
        passed &= set(by)=={0,2} and by[0]['rate']>0 and by[2]['rate']<=.8*by[0]['rate'] and bool(by[2]['rates'] and by[0]['rates']) and by[2]['median']<by[0]['median']
    return by,passed

if __name__=='__main__':
    for name in sys.argv[1:]:
        by,ok=evaluate(name)
        print(name,ok)
        for k,x in by.items():
            c=x['total']
            print(k,dict(c),x['rate'],x['median'])
            print('ms', {i:round(c[i]/240000/max(1,c['attempts']),4) for i in ['cp','pss','crs','project','wait','work']})
