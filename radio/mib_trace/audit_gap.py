"""Check ordinary SI transport independently of inferred CFI counts."""
from pathlib import Path
from collections import Counter
import json, sys, hashlib, statistics

def audit(path, image):
    data=json.loads(Path(path).read_text())
    assert hashlib.sha256(Path(image).read_bytes()).hexdigest()==data['sha256']
    total=Counter()
    pairs=[]
    limit=8 if Path(image).stem=="gap8" else 4
    rescues=0
    for s in data['sessions']:
        if s['status']!='complete':
            print(s['index'],s['status'])
            continue
        d=s['gap']
        v=s['si']
        accepted=sum(d['i'+str(i)] for i in range(1,limit+1))
        iterations=sum(i*d['i'+str(i)] for i in range(1,limit+1))+limit*d['x']
        if limit==8:
            early=sum(d['i'+str(i)] for i in range(1,5))
            assert d['ub']==early and d['ur']==accepted-early
            assert d['cb']<=early and d['cr']<=d['ur'] and d['cx']<=d['x']
            assert d['cb']+d['cr']<=d['ac'] and d['cx']<=d['xc']
            rescues+=int(d['ur']>0)
        assert min(d.values())>=0 and d['u']<=iterations-accepted
        assert d['g']==v['grants']==accepted+d['pre']+d['turbo']+d['x']
        assert accepted==v['si_crc']==s['full']['status0']
        assert s['hyp']['mode']==0 and v['si_pairs']<=12
        for key,n in [('a',accepted),('x',d['x'])]:
            e,p,t,r,z,c,f,b,l=(d[key+j] for j in 'eptszcnbr')
            assert z+c+f<=p<=e and b<=n and l<=n and l<=r
            assert (p<e)==(b>0)
        if accepted and d['x'] and d['ap'] and d['xp']:
            pairs.append([100*(d['a'+j]/d['ap']-d['x'+j]/d['xp']) for j in 'zcn'])
        print(s['index'],d['g'],accepted,d['x'],d['ab'],d['xb'],d['ar'],d['xr'])
        total.update(d)
    print(dict(total))
    if limit==8:print('rescue sessions',rescues,'repeatability',rescues>=2)
    print('paired',len(pairs),'median accept-exhaust pp', [round(statistics.median(c),4) for c in zip(*pairs)])
    assert len(data['sessions'])==9 and all(s['status']=='complete' for s in data['sessions'])

if __name__=='__main__':
    for path in sys.argv[2:]:
        audit(path,sys.argv[1])
