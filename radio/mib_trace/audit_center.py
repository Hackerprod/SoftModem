"""Validate receiver timing from aggregate counters. Never infer MIB payloads."""
import hashlib, json, math, sys
from itertools import groupby
from statistics import median
from pathlib import Path

def rnd(x):
    return int(math.copysign(math.floor(abs(x)+.5),x))

def replay(t,a):
    """Reconstruct radio deadlines independently of the firmware ring layout."""
    edges=[]
    periods=[]
    valid=[0]*4
    for k,r in enumerate(t):
        f=r['frame']
        assert r['k']==k and r['refs']==len(edges)
        assert f==t[0]['frame']+50*k
        fixed=r['deadline']-r['correction']
        shift=guard=0
        pred=-2**31
        if periods:
            df=f-edges[-1][0]
            dt=median(periods[-23:])*df
            last=edges[-1][1]
            if a:
                shift=last+rnd(dt)-4800-fixed
                if abs(shift)>=1200000:
                    shift,guard=0,1
            if r['cap']:
                pred=rnd((dt-(r['elapsed']-last))*.064)
        assert (r['correction'],r['guard'],r['pred'])==(shift,guard,pred),(a,k,shift,r)
        direct=r['stage']==4 and 0<=r['peak_start']<=640
        base=int(direct)+2*int(0<=pred<=640)
        if 'measured_mhz' in r:
            assert r['try']==base*(5 if r['stage']==4 else 1)
            assert (r['measured_mhz']!=-2**31)==(r['stage']==4)
        else:
            assert r['try']==base
        assert r['cap'] or (r['elapsed']==-2**63 and r['stage']==0)
        for x,y in [('confirmed','valid'),('valid','crc'),('crc','try'),('error','try')]:
            assert not r[x]&~r[y]
        for i in range(4):
            if r['confirmed']&(1<<i): assert valid[i]
            valid[i]+=bool(r['valid']&(1<<i))
        if direct:
            raw=15+8*rnd(((r['peak_start']/.064+104000)/15-15)/8)
            assert rnd((raw*15-104000)*.064)==r['peak_start']
            boundary=r['elapsed']+raw*15-104000
            if edges: periods.append((boundary-edges[-1][1])/(f-edges[-1][0]))
            edges.append((f,boundary))
    return len(edges)

def metrics(t,b=1):
    """Gaps include head and tail. A recovery requires a prior confirmation."""
    z=[bool(r['confirmed']&(2*b)) for r in t]
    runs=[(b,len(list(g))) for b,g in groupby(z)]
    gaps=[n for b,n in runs if not b]
    rec=[n for b,n in runs[1:-1] if not b]
    def bins(first):
        return sum(any(z[i:i+2]) for i in range(first,first+360,2))
    def span(i,j):
        return round((t[j]['elapsed']-t[i]['elapsed'])/240e6,6) if t[i]['cap'] and t[j]['cap'] else None
    def totals(bit):
        return [sum(bool(r[k]&bit) for r in t) for k in ['try','crc','valid','confirmed']]
    print('direct/projected',totals(b),totals(2*b),'stage',[sum(r['stage']==i for r in t) for i in range(5)],
          'outside',sum(r['cap'] and r['refs']>=2 and not 0<=r['pred']<=640 for r in t))
    print('cold/warm',bins(0),bins(4),'warm hits',sum(z[4:364]),'end',list(map(int,z[360:])),
          'seconds',span(0,360),span(4,364),span(0,365))
    print('first/last',[next((i for i in seq if z[i]),None) for seq in (range(len(z)),reversed(range(len(z))))],
          'gap slots',gaps[:16],'recoveries',len(rec),max(rec,default=0),'longest run',max((n for b,n in runs if b),default=0))
    print('shift us',min(r['correction'] for r in t)/240,max(r['correction'] for r in t)/240,
          'guard',sum(r['guard'] for r in t),'phase',t[0]['frame']%4)

def audit(s,partial=False):
    rows=s['trace']
    print(s['order'],len(rows))
    for j,r in enumerate(rows):
        assert r['arm']==int(s['order'][j%2]=='B')
        assert r['frame']==rows[0]['frame']+25*j
    if not partial:
        assert s['check'] and s['status']=='complete' and len(rows)==732
        q=s['rows'][0]
        assert q['pbch_slots']==len(rows) and q['pbch_captures']==sum(r['cap'] for r in rows)
        for key,field in zip(['attempts','crc','valid','decode_errors'],['try','crc','valid','error']):
            assert q[key]==sum(r[field].bit_count() for r in rows)
        assert q['confirmed']==len({(r['arm'],bit) for r in rows for bit in (1,2,4,8) if r['confirmed']&bit})
        print('device errors',q['errors'],q['decode_errors'],q['alloc_error'])
    for a in range(2):
        t=[r for r in rows if r['arm']==a]
        print('arm',a,'references',replay(t,a))
        if len(t)==366:
            metrics(t)
            if 'measured_mhz' in t[0]:
                metrics(t,4)
                for bit in (1,2):
                    pairs=[r['confirmed'] for r in t if r['try']&(4*bit)]
                    print('pair',bit,len(pairs),[sum(bool(m&bit)==x and bool(m&(4*bit))==y for m in pairs) for x,y in ((0,0),(1,0),(0,1),(1,1))])

if __name__=='__main__':
    data=json.loads(Path(sys.argv[1]).read_text())
    assert data['sha256']==hashlib.sha256(Path(sys.argv[2]).read_bytes()).hexdigest()
    assert all(('measured_mhz' in r)==(Path(sys.argv[2]).name=='residual.bin') for s in data['sessions'] for r in s['trace'])
    assert [(s['order'],s['tune_offset']) for s in data['sessions']]==[('AB',0),('BA',40)]
    for s in data['sessions']: audit(s)

