"""Read aggregate global SSS diagnostics and verify that all observations are paired."""
import json, statistics as st
from pathlib import Path

def read(run):
    lines=run["out"].splitlines()
    meta=dict(w.split("=",1) for w in lines[-1].split() if "=" in w)
    rows=[]
    for line in lines:
        if not line.startswith("G "): continue
        _,ab,check,scores=line.split()
        assert check=="check=1/1/1/1",check
        *arms,frozen=scores.split(";")
        vals=[tuple(map(float,a.split("/"))) for a in arms]
        assert len(vals)==4 and all(len(x)==4 for x in vals)
        rows.append((vals,float(frozen.split("=")[1])))
    assert len(rows)==int(meta["pss"]) and meta["errors"]=="0"
    assert sum(v[0][2] for v,_ in rows)==int(meta["sss"])
    hits=sum(v[1][2] for v,_ in rows)
    assert hits==int(meta['matches']) and hits<=1
    assert int(meta['attempts'])==(16 if hits else 0)
    assert meta["branch_nodec"]==meta["branch_track"]
    assert int(meta['pss_tries'])==hits and float(meta['p95_samples'])==-1
    print("last check",meta["pss_hits"],"gaps",meta["skipped"],"pairs",meta["interblock"],"negative",meta["negative"],"CRC",*[meta[k] for k in ("branch_fixed","branch_nodec","branch_track")])
    print(run["cmd"],meta["bursts"],len(rows),[int(sum(v[i][2] for v,_ in rows)) for i in range(4)],meta["attempts"],meta["coherent"],run["events"])
    return rows

def report(group,rows):
    pairs=[(v,f) for v,f in rows if v[0][0]>0]
    print(group,len(rows),len(pairs))
    if not pairs:return
    for i in range(4):
        s=[v[i] for v,f in pairs]
        print(i,"median,peak,accepted,changed",round(st.median(r[0] for r in s),5),max(r[0] for r in s),int(sum(r[2] for r in s)),int(sum(r[3] for r in s)))
    print("raw/norm",[[sum(v[0][2]==a and v[1][2]==b for v,f in rows) for b in range(2)] for a in range(2)])
    print("frozen median delta",round(st.median(f-v[0][0] for v,f in pairs),5),"better",sum(f>v[0][0] for v,f in pairs))
    print("raw >=0.4", sum(v[0][0]>=.4 for v,f in pairs),"norm >=0.4",sum(v[1][0]>=.4 for v,f in pairs))

runs=json.loads(Path(__file__).with_name('ensayos.json').read_text(encoding='utf-8-sig'))['tests']
for group,sub in [('target',runs[:4]),('controls',runs[4:6]),('repeat',runs[6:])]:
    report(group,[r for t in sub for r in read(t)])
