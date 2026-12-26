"""Independently compare the four software paths on a shared synthetic input."""
from audit_known import classify
from pathlib import Path
from hashlib import sha256
from itertools import product
from collections import Counter
import json,sys

def audit(data):
    binary=Path('jointknown.bin').read_bytes()
    assert sha256(binary).hexdigest()==data['sha256'] and sha256(binary[:-32]).digest()==binary[-32:]
    assert data['ready'] and data['stack_min']>0 and len(data['rows'])==120
    rows=data['rows']
    for i,((p,s),kind,hz) in enumerate(product(((1,0),(2,3),(4,1)),('valid','bad_crc'),(0,3000,-3000,4000,-4000))):
        block=rows[4*i:4*i+4]
        assert len({(r['stage'],r['peak_start'],r['measured_mhz']) for r in block})==1
        for b,r in enumerate(block):
            assert tuple(r[k] for k in ('id','ports','seg','kind','cfo','branch'))==(i,p,s,kind,hz,b)
            assert r['tried']==int(not b or r['stage']==4 and 0<=r['peak_start']<=640)
            if r['tried']:
                assert r['start']==(r['peak_start'] if b&2 else 24)
                assert r['corr_mhz']==(r['measured_mhz'] if b&1 else hz*1000)
            r['outcome']=classify(r) if r['tried'] else 'skipped'
    for hz in (0,3000,-3000,4000,-4000):
        w=[r for r in rows if r['cfo']==hz and not r['branch']]
        print(hz,Counter((r['stage'],r['peak_start']-24,r['measured_mhz']/1000-hz) for r in w))
    for b in range(4):
        print(b,Counter((r['kind'],r['outcome']) for r in rows[b::4]))
    assert all(r['outcome']==('match' if r['kind']=='valid' else 'reject') for r in rows)
if __name__=='__main__':audit(json.loads(Path(sys.argv[1]).read_text()))
