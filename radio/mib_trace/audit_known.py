"""Reconstruct the board matrix independently of the generator."""
from collections import Counter
from itertools import product
from pathlib import Path
from hashlib import sha256
import json, sys

def classify(r):
    expected=[1,50,1,2,548+r['seg'],r['ports']]
    actual=[r[k] for k in ('ok','nprb','phich_ext','phich_res','sfn','decoded_ports')]
    if r['raw']<0: return 'internal'
    if r['raw']==0: return 'reject'
    if r['raw']==1 and r['kind']=='valid' and actual==expected: return 'match'
    return 'false'

def audit(data):
    b=Path('known.bin').read_bytes()
    assert data['sha256']==sha256(b).hexdigest() and sha256(b[:-32]).digest()==b[-32:]
    assert data['ready'] and data['stack_min']>0 and len(data['rows'])==600
    rows=iter(data['rows'])
    specs=product(((1,0),(2,3),(4,1)),('valid','bad_crc'),(0,3000,-3000,4000,-4000))
    for i,((p,seg),kind,hz) in enumerate(specs):
        for mode,corr in zip(('exact','zero','half','inverted'),(hz,0,hz//2,-hz)):
            for offset in (0,1,-1,8,-8):
                r=next(rows)
                assert tuple(r[k] for k in ('id','ports','seg','kind','cfo','mode','corr','offset'))==(i,p,seg,kind,hz,mode,corr,offset)
                assert all(r[k] in (0,1) for k in ('fstd','port','deg','degf'))
                assert r['fstd'] or (not r['port'] and not r['degf'] and r['f']==-1)
                r['outcome']=classify(r)
    rows=data['rows']
    for kind in ('valid','bad_crc'):
        sub=[r for r in rows if r['kind']==kind]
        primary=[r for r in sub if r['mode']=='exact' and not r['offset']]
        print(kind,'primary',dict(Counter(r['outcome'] for r in primary)),'all',dict(Counter(r['outcome'] for r in sub)))
    print('diagnostics',[(k,sum(r[k] for r in rows)) for k in ('fstd','port','deg','degf')])
    for mode in ('exact','zero','half','inverted'):
        sub=[r for r in rows if r['kind']=='valid' and r['mode']==mode and r['cfo']]
        hits=lambda a: sum(r['outcome']=='match' for r in a)
        print(mode,'nonzero, by offset 0,+1,-1,+8,-8',[hits([r for r in sub if r['offset']==k]) for k in (0,1,-1,8,-8)],
              'center by port',[hits([r for r in sub if not r['offset'] and r['ports']==p]) for p in (1,2,4)])
    for r in rows:
        if r['outcome'] in ('internal','false') or (r['mode']=='exact' and not r['offset'] and r['kind']=='valid' and r['outcome']!='match'):
            print('exception',r)
    assert all(r['outcome']==('match' if r['kind']=='valid' else 'reject') for r in rows if r['mode']=='exact' and not r['offset'])
    assert not any(r['outcome'] in ('internal','false') for r in rows)

if __name__=='__main__':
    audit(json.loads(Path(sys.argv[1]).read_text()))

