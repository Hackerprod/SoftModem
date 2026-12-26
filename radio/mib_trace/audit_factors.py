"""Validate all impairment trials, including skipped searches and wrong accepts."""
from pathlib import Path
from statistics import median
import json,hashlib,sys

def label(c):
    if c<7:return ['Clean','+5 ppm','-5 ppm','+20 ppm','-20 ppm','+200 ppm','-200 ppm'][c]
    f,i=divmod(c-7,4)
    return ['Noise','Tone','DC','Clip','IQ'][f]+' '+['low','high'][i//2]+' '+['sync','PBCH'][i%2]

def good(r):return r['id']%10<5

def audit(data):
    rows=data['rows']
    assert len(rows)==810 and data['ready'] and data['stack_min']>0
    assert data['sha256']==hashlib.sha256(Path('factors.bin').read_bytes()).hexdigest()
    for j,r in enumerate(rows):
        c,i=divmod(j,30)
        assert (r['cond'],r['id'])==(c,i)
        assert r['tried']==(15 if r['stage']==4 and 0<=r['peak_start']<=640 else 1)
        assert not r['outside'] and r['base2']>0
        assert not r['raw']&~r['tried'] and not r['match']&~r['raw']
        assert not r['fstd']&~r['tried'] and not r['errors']&~r['tried']
        assert r['stage']==4 or r['measured_mhz']==-2**31
        if not c:
            assert not r['changed'] and not r['delta2'] and r['tried']==15
            assert r['raw']==r['match']==(15 if good(r) else 0)
        if c not in (19,20,21,22):assert not r['clip']
    print('diagnostics',[(k,sum(r[k] for r in rows)) for k in ('outside','sat','clip')])
    print('internal',sum(r['errors'].bit_count() for r in rows),'wrong',sum((r['raw']&~r['match']).bit_count() for r in rows if good(r)),
        'bad accepted',sum(r['raw'].bit_count() for r in rows if not good(r)),'neg tried',sum(r['tried'].bit_count() for r in rows if not good(r)))
    print('condition, accepted sync, exact, estimated CFO, estimated start, both, bad accepted, skipped positives, median abs CFO err Hz, median abs start error, altered words, ADC, clip')
    for c in range(27):
        w=rows[30*c:30*(c+1)]
        v=[r for r in w if good(r)]
        a=[r for r in v if r['tried']==15]
        ppm=[0,5,-5,20,-20,200,-200][c] if c<7 else 0
        errors=[abs(r['measured_mhz']/1000-[0,3000,-3000,4000,-4000][r['id']%5]/(1+ppm*1e-6)) for r in a]
        print(label(c),sum(r['stage']==4 for r in w),*[sum(bool(r['match']&b) for r in v) for b in (1,2,4,8)],
            sum(r['raw'].bit_count() for r in w if not good(r)),15-len(a),
            round(median(errors),2) if a else '-',median(abs(r['peak_start']-24) for r in a) if a else '-',
            *[sum(r[k] for r in w) for k in ('changed','sat','clip')])
if __name__=='__main__':audit(json.loads(Path(sys.argv[1]).read_text()))

