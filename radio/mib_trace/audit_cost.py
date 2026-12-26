"""Audit receiver transport, actual timing and rejected decisions separately."""
from pathlib import Path
from collections import Counter
import json,hashlib,sys

def audit(name):
    p=Path(name)
    active=p.stem.startswith("cost_active")
    image=p.with_name(p.stem.rsplit("_",1)[0]+".bin")
    data=json.loads(p.read_text())
    assert hashlib.sha256(image.read_bytes()).hexdigest()==data['sha256']
    total=Counter()
    rows=[]
    for s in data['sessions']:
        if s['status']!='complete':
            print(s['index'],s['status'])
            continue
        c,g,t,v,h=s['cost'],s['gap'],s['grid'],s['si'],s['hyp']
        assert c['active']==int(active) and not c['mode'] and not c['unsupported']
        assert min(c.values())>=0 and min(t.values())>=0 and min(g.values())>=0
        assert t['links']==max(0,v['si_pairs']-1) and not t['bad'] and t['mhz']==240
        assert t['work']>=t['si']+t['mask'] and t['si']>=c['cycles']
        assert c['saved']<=c['cycles'] and c['skip']<=c['calls']
        hist=[g['i'+str(j)] for j in range(1,9)]
        assert g['ub']==sum(hist[:4]) and g['ur']==sum(hist[4:])
        assert sum(hist)==s['full']['status0']==v['si_crc']
        assert g['g']==v['grants']==g['pre']+g['turbo']+sum(hist)+g['x']+c['stopped']
        assert c['uper']==c['crc']<=g['ur']
        assert c['cut4']+c['cut6']<=g['x']+c['stopped']+g['ur']
        assert not c['stopped'] if not active else c['stopped']==c['cut4']+c['cut6']
        calls=sum(j*n for j,n in enumerate(hist,1))+8*g['x']
        if active:
            calls+=4*c['cut4']+6*c['cut6']
            assert not (c['saved'] or c['skip'] or c['crc'])
        else:
            assert 4*c['cut4']+2*c['cut6']-3*c['crc']<=c['skip']<=4*c['cut4']+2*c['cut6']
        assert c['calls']==calls
        for step in ('24','46','68'):
            assert sum(c[k+step] for k in 'zlh')==g['x']
        for z in (c,g,t):total.update(z)
        total.update(dict(attempts=v['si_attempts'],pairs=v['si_pairs'],captures=v['si_cap'],
            rescues=int(g['ur']>0),inferred=h['inferred1'],accepted=sum(hist),
            retained=sum(hist)-c['uper'],direct=v['si_attempts']-s['full']['p00']-s['full']['errors'],cfi_errors=s['full']['errors'],other=h['inferred2']+h['inferred3']))
        rows.append([p.stem,s['index'],v['si_pairs'],t['skips'],g['g'],g['ub'],g['ur'],g['x'],
            c['cut4'],c['cut6'],c['uper'],calls,c['skip'],c['cycles'],c['saved'],c['overhead']])
    z=total
    ratio=(z['saved']-z['overhead'])/max(1,z['cycles'])
    ok=len(rows)==9 and not active and z['rescues']>=2 and not z['crc'] and ratio>=.1 and not (z['turbo'] or z['pre'])
    return z,rows,ratio,ok

if __name__=='__main__':
    for name in sys.argv[1:]:
        z,rows,ratio,ok=audit(name)
        print(name,len(rows),dict(z),round(ratio,4),ok)
        assert len(rows)==9
