"""Verify the on-board DC control against Python-generated inputs."""
from audit_factors import good
from verify_factors import fnv
from gen_joint_known import generate,bank
import numpy as np
from pathlib import Path
import hashlib,json,sys
from statistics import median

def audit(d):
    rows=d['rows']
    assert len(rows)==150 and d['stack_min']>0 and d['ready']
    assert d['sha256']==hashlib.sha256(Path('dcbench.bin').read_bytes()).hexdigest()
    for i in range(30):
        p,s=bank.CONFIGS[i//10]
        words,_=generate(p,s,'bad_crc' if i%10>=5 else 'valid',bank.FREQUENCIES[i%5])
        u=words.astype(np.int64)
        xy=np.array([((u>>10)+512)%1024-512,(u+512)%1024-512])
        gain=6/np.sqrt(xy[:,8025:12600].var(axis=1).sum())
        scaled=(np.sign(xy)*np.floor(abs(xy)*gain+.5)).astype(np.int64)
        for j,dc in enumerate(((0,0),(38,0),(-38,0),(0,38),(0,-38))):
            r=rows[5*i+j]
            assert (r['id'],r['variant'],r['tried'])==(i,j,3)
            x,y=scaled+np.array(dc)[:,None]
            assert 511>=max(x.max(),y.max()) and min(x.min(),y.min())>=-512
            assert fnv(((x&1023)<<10)|(y&1023))==r['checksum']
            v=np.array([x,y])[:,8025:12600]
            fraction=np.sum(v.mean(axis=1)**2)/np.sum((v*v).mean(axis=1))
            assert abs(fraction*1e6-r['dc_ppm'])<=1
            assert not r['sat'] and not r['errors']
    print('wrong',sum((r['raw']&~r['match']).bit_count() for r in rows if good(r)),
          'bad_crc accepted',sum(r['raw'].bit_count() for r in rows if not good(r)))
    for j in range(5):
        w=rows[j::5]
        print('variant',j,'median DC ppm',median(r['dc_ppm'] for r in w))
        for hz in (0,3000,-3000,4000,-4000):
            v=[r for r in w if good(r) and bank.FREQUENCIES[r['id']%5]==hz]
            print(hz,[sum(bool(r['match']&b) for r in v) for b in (1,2)])
    assert all(r['raw']==r['match']==3 for r in rows[::5] if good(r))
    assert not any(r['raw'] for r in rows if not good(r))
if __name__=='__main__':audit(json.loads(Path(sys.argv[1]).read_text()))

