"""Audit aggregate front-end observations or the paired DC-removal experiment."""
import hashlib, json, sys
from pathlib import Path
from statistics import median
from audit_driftpb import verify,coverage,BITS
from audit_pbch import count,pairs
ABSENT=-2**31
F='fpow_milli frail fpeak fdc_ppm fnc_ppm fiq_ppm ftone_ppm fus'.split()

def stats(w):
    return [median([r[k] for r in w if r[k]!=ABSENT] or [ABSENT]) for k in F+['measured_mhz']]

def check(s,dc):
    rows=s['trace']
    q=s['rows'][0]
    assert s['check'] and s['status']=='complete' and s['order']=='AB' and s['tune_offset']==0
    assert len(rows)==q['pbch_slots'] and sum(r['cap'] for r in rows)==q['pbch_captures']
    print('session',s['seconds'],q['direct'],q['hypothesis'],q['hits40'],q['errors'],q['decode_errors'])
    if not rows:return
    assert len(rows)==732
    for i,r in enumerate(rows):
        assert r['arm']==i%2 and r['frame']==rows[0]['frame']+25*i
        expected=0<=r['pred']<=640 and (dc or r['stage']==4)
        assert (r['fus']>=0)==expected
        if not expected:assert all(r[k]==ABSENT for k in F)
        else:
            assert 0<=r['frail']<=9150 and 0<=r['fpow_milli']<=1000*r['fpeak']
            for k in ('fdc_ppm','fnc_ppm','ftone_ppm'):assert r[k]==ABSENT or 0<=r[k]<=1000000
        if dc:
            assert r['try']==((15 if r['stage']==4 else 5) if expected else 0)
            assert not r['valid']&~r['crc'] and not r['crc']&~r['try'] and not r['confirmed']&~r['valid']
    for k,v in zip(('try','crc','valid','error'),('attempts','crc','valid','decode_errors')):
        assert sum(r[k].bit_count() for r in rows)==q[v]
    assert sum(any(r['confirmed']&b for r in rows if r['arm']==a) for a in (0,1) for b in BITS)==q['confirmed']
    for a in (0,1):
        t=rows[a::2]
        replay=[r.copy() for r in t]
        if dc:
            # Replay timing and median diagnostics separately from the new branch masks.
            for r in replay:
                r['try']=(1+(2 if r['stage']==4 else 0)+(12 if r['med_mhz']!=ABSENT else 0)) if 0<=r['pred']<=640 else 0
                for key in ('confirmed','valid','crc','fstd','error','internal'):r[key]=0
        w=[r for r in t if r['fus']>=0]
        print('arm',a,'references',verify(replay,a),'measured',len(w),'rail',sum(r['frail'] for r in w),
              'max us',max((r['fus'] for r in w),default=None),'guards',sum(r['guard'] for r in t))
        for bit in BITS:
            print(bit,[count(t,k,bit) for k in ('try','crc','valid','confirmed')],coverage(t,bit))
        if not a: continue
        v=[r for r in w if r['stage']==4]
        for ok in (0,1):
            g=[r for r in v if r['valid']&1==ok]
            if g:print('F valid',ok,len(g),stats(g))
        if dc:
            for high in (True,False):
                g=[r for r in v if (abs(r['measured_mhz'])>=2450000)==high]
                print('high',high,len(g),'fixed',pairs(g,1,4),'pss',pairs(g,2,8),'confirmed',[count(g,'confirmed',b) for b in BITS])
                h=[r for r in g if r['fstd']&10==10]
                if h:print('FSTD',len(h),[median(r[k] for r in h) for k in ('f1','f3')])
            print('last60',[count(t[-60:],'valid',b) for b in BITS])

if __name__=='__main__':
    path=Path(sys.argv[1])
    data=json.loads(path.read_text())
    name=path.name.split('_')[0]
    assert data['sha256']==hashlib.sha256(Path(name+'.bin').read_bytes()).hexdigest()
    assert len(data['sessions'])==2
    for s in data['sessions']:check(s,name=='dcprobe')

