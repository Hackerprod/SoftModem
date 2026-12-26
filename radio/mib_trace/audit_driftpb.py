"""Replay capture timing and compare accepted payload decisions, never payload contents."""
import hashlib, json, sys
from pathlib import Path
from itertools import groupby
from statistics import median
from audit_center import replay
from audit_pbch import pairs, count, med

ABSENT=-2**31
BITS=(1,2,4,8)

def verify(t,a):
    """Reconstruct all four choices from aggregate, rounded millihertz readings."""
    history=[]
    view=[]
    for r in t:
        predicted=0<=r['pred']<=640
        direct=r['stage']==4
        if direct:
            assert r['measured_mhz']!=ABSENT
            history.append(r['measured_mhz'])
        if direct and len(history)>=5:
            assert r['med_mhz']==median(history[-5:])
            delta=r['base_mhz']+r['med_mhz']-median(history[:5])
            if 'high' in r:
                assert abs(r['half_mhz']-(r['base_mhz']+r['med_mhz'])/2)<=1
                if r['med_mhz']!=2450000: assert r['high']==int(r['med_mhz']>2450000)
            else: assert abs(r['delta_mhz']-delta)<=2
        else:
            assert r['med_mhz']==r.get('delta_mhz',r.get('half_mhz'))==ABSENT
        mask=1+(2 if direct else 0)+(12 if direct and len(history)>=5 else 0)
        assert r['try']==(mask if predicted else 0)
        for x,y in [('confirmed','valid'),('valid','crc'),('crc','try'),('error','try'),('internal','error'),('fstd','try')]:
            assert not r[x]&~r[y]
        if r['fstd']&1:
            for key in ['r02','r13','h2','h3']:
                assert 0<=r[key]<=1000000
            assert min(r['r02'],r['r13'])-2<=r['f0']<=max(r['r02'],r['r13'])+2
        # Replay only the timing fields using the pre-existing two-start checker.
        v=r.copy()
        v.pop('measured_mhz')
        v['try']=int(direct and 0<=r['peak_start']<=640)+2*predicted
        for key in ['confirmed','valid','crc','error']: v[key]=0
        view.append(v)
    return replay(view,a)

def coverage(t,b):
    z=[int(bool(r['confirmed']&b)) for r in t]
    bins=lambda start:sum(any(z[i:i+2]) for i in range(start,start+360,2))
    return [bins(0),bins(4),''.join(map(str,z[360:])),max((len(list(g)) for v,g in groupby(z) if not v),default=0)]

def summary(t):
    w=[r for r in t if r['try']==15]
    def hits(rows): return [count(rows,'valid',b) for b in BITS]
    def hz(rows): return [round(median(r[f] for r in rows)/1000,1) for f in ['measured_mhz','med_mhz','half_mhz' if 'high' in t[0] else 'delta_mhz']] if rows else []
    for name,rows in [('common',w),('first',[r for r in w if r['k']<60]),('last',[r for r in w if r['k']>=306])]:
        print(name,len(rows),hits(rows),hz(rows))
    if 'high' in t[0]:
        for high in [1,0]:
            pool=[r for r in w if r['high']==high]
            print('high',high,len(pool),hits(pool),'confirmed',[count(pool,'confirmed',b) for b in BITS])
            for i,b in enumerate((1,2,4)):
                common=[r for r in pool if r['fstd']&b and r['fstd']&8]
                print('vs H',b,pairs(pool,b,8),'FSTD',len(common),
                      med([[r['f'+str(i)]/1e6,r['f3']/1e6] for r in common]))
    for b in BITS[1:]: print('valid fixed vs',b,pairs(w,1,b))
    for flag in [False,True]:
        rows=[r for r in w if r['fstd']&1 and bool(r['valid']&1)==flag]
        print('fixed outcome',flag,len(rows),med([[r[k]/1e6 for k in ('a0','b0','h2','h3','r02','r13','f0','f1','f2','f3')]+
              [(r['e2f']-r['e0'])/100,(r['e3f']-r['g0'])/100] for r in rows]))
    print('miss all',sum(r['valid']==0 for r in w),'only fixed',sum(r['valid']==1 for r in w))

def audit(s):
    rows=s['trace']
    q=s['rows'][0]
    print('session',s['seconds'],q)
    assert s['check'] and s['status']=='complete' and s['order']=='AB' and s['tune_offset']==0
    assert len(rows)==q['pbch_slots'] and sum(r['cap'] for r in rows)==q['pbch_captures']
    if not rows: return
    assert len(rows)==732
    for i,r in enumerate(rows):
        assert r['arm']==i%2 and r['frame']==rows[0]['frame']+25*i
    for x,y in zip(('try','crc','valid','error'),('attempts','crc','valid','decode_errors')):
        assert sum(r[x].bit_count() for r in rows)==q[y]
    assert sum(any(r['confirmed']&b for r in rows if r['arm']==a) for a in (0,1) for b in BITS)==q['confirmed']
    for a in (0,1):
        t=rows[a::2]
        print('arm',a,'refs',verify(t,a),'guard',sum(r['guard'] for r in t),'ticks',max(abs(r['elapsed']-r['deadline']) for r in t if r['cap']))
        print('rejects',[(k,sum(r[k].bit_count() for r in t)) for k in ('deg','degf','port','internal','error')])
        for b in BITS:
            print('bit',b,[count(t,k,b) for k in ('try','crc','valid','confirmed','fstd')],coverage(t,b))
        if a: summary(t)

if __name__=='__main__':
    data=json.loads(Path(sys.argv[1]).read_text())
    half=Path(sys.argv[1]).name.startswith('halfpb')
    assert data['sha256']==hashlib.sha256(Path('halfpb.bin' if half else 'driftpb.bin').read_bytes()).hexdigest()
    assert len(data['sessions'])==(1 if half else 2)
    for s in data['sessions']: audit(s)

