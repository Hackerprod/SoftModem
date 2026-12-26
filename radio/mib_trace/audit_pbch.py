"""Check timing, paired PBCH outcomes and aggregate diagnostic signals."""
from pathlib import Path
import hashlib, json, sys
from statistics import median
from audit_center import replay
from center_tables import summarize

def count(t,field,bit):
    return sum(bool(r[field]&bit) for r in t)

def pairs(t,i,j):
    # Counts in the order neither, original only, alternative only, both.
    return [sum(bool(r['valid']&i)==u and bool(r['valid']&j)==v for r in t)
            for u,v in [(0,0),(1,0),(0,1),(1,1)]]

def check(t,a):
    # Replay the original scheduler on a view containing only the two controls.
    view=[]
    for r in t:
        base=r.copy()
        base.pop('measured_mhz')
        for k in ('try','valid','crc','confirmed','error'): base[k]&=3
        view.append(base)
        assert not r['internal']&~r['error']
        assert not (r['port']|r['degf'])&~r['fstd']
        assert not r['fstd']&~r['try']
        for i in range(2):
            ok=r[f'cp{i}']!=-2**31
            assert bool(r['try']&(4<<i))==ok
            assert not ok or r['try']&(1<<i)
            q=r[f'q{i}']
            if q!=360000: assert (q>360000)==bool(r['cpok']&(1<<i))
        for i in range(4):
            bit=1<<i
            for f in 'abrf': assert -1<=r[f+str(i)]<=1000000
            if not r['fstd']&bit: assert r[f'f{i}']==-1
            if r['confirmed']&bit: assert r['valid']&bit
            if r['valid']&bit: assert r['crc']&bit
            if r['crc']&bit: assert r['try']&bit
    return replay(view,a)

def feature(r,i):
    keys=['q'+str(i%2)]+[f+str(i) for f in 'abegrf']
    return [None if r[k] in (-2**31,) or (r[k]<0 and k[0] not in 'eg') else
        r[k]/(100 if k[0] in 'eg' else 1e6) for k in keys]

def med(rows):
    return [round(median(u),4) if (u:=[v for v in col if v is not None]) else None
            for col in zip(*rows)]

def compare(w,i):
    # The 4-port retry is conditional, compare like with like.
    b=1<<i
    for retry in [False,True]:
        pool=[r for r in w if bool(r['fstd']&b)==retry and not r['internal']&b]
        for passing in (False,True):
            sub=[r for r in pool if bool(r['crc']&b)==passing]
            if sub: print('retry',int(retry),'crc',int(passing),len(sub),med([feature(r,i) for r in sub]))
    # Match a miss with flanking successes on the same relative frame phase.
    delta=[]
    for r in w:
        if r['crc']&b or r['internal']&b: continue
        matches=[s for s in w if s['crc']&b and (s['frame']-r['frame'])%4==0]
        left=[s for s in matches if s['k']<r['k']]
        right=[s for s in matches if s['k']>r['k']]
        if left and right:
            delta.append([x-(l+h)/2 if None not in (x,l,h) else None for x,l,h in
                          zip(feature(r,i),feature(left[-1],i),feature(right[0],i))])
    print('paired miss minus neighbors',len(delta),med(delta))

def session(s):
    rows=s['trace']
    assert s['check'] and s['status']=='complete'
    q=s['rows'][0]
    print(s['order'],s['seconds'],q)
    if not rows:
        assert not q['pbch_slots']
        return
    assert len(rows)==q['pbch_slots']==732
    assert sum(r['cap'] for r in rows)==q['pbch_captures']
    for k,r in enumerate(rows):
        assert r['arm']==int(s['order'][k%2]=='B') and r['frame']==rows[0]['frame']+25*k
    for field,key in zip(('try','crc','valid','error'),('attempts','crc','valid','decode_errors')):
        assert sum(r[field].bit_count() for r in rows)==q[key]
    assert sum(any(r['confirmed']&b for r in rows if r['arm']==a) for a in (0,1) for b in (1,2,4,8))==q['confirmed']
    for a in (0,1):
        t=[r for r in rows if r['arm']==a]
        print('arm',a,'refs',check(t,a),'guard',sum(r['guard'] for r in t),
              'max timing ticks',max(abs(r['elapsed']-r['deadline']) for r in t if r['cap']))
        print('counts',[(k,sum(r[k].bit_count() for r in t)) for k in ('deg','degf','port','internal','error')])
        for b in (1,2,4,8):
            print('bit',b,[count(t,k,b) for k in ('try','crc','valid','confirmed','fstd')])
        for b in (2,8): print(summarize(s,a,b))
        for b in (1,2):
            common=[r for r in t if r['try']&b and r['try']&(4*b)]
            for w in (common,[r for r in common if r['stage']==4]):
                print('CP',b,'all',pairs(w,b,4*b),'eligible',pairs([r for r in w if r['cpok']&b],b,4*b))
        w=[r for r in t if r['stage']==4 and r['try']&3==3]
        print('stage4 direct/projected',len(w),pairs(w,1,2))
        if a:
            for i in (0,1):
                print('branch',i)
                compare(w,i)

if __name__=='__main__':
    data=json.loads(Path(sys.argv[1]).read_text())
    assert data['sha256']==hashlib.sha256(Path('pbch.bin').read_bytes()).hexdigest()
    assert [(s['order'],s['tune_offset']) for s in data['sessions']]==[('AB',0),('BA',40)]
    for s in data['sessions']: session(s)

