"""Reproduce the paired summaries without including incomplete UART records."""
import json, statistics as st
from pathlib import Path

def stats(rows):
    # Include only paired valid observations when comparing with the nominal case.
    for name in rows[0]:
        pairs=[(r["base"], r[name]) for r in rows if r["base"][0]>=0 and r[name][0]>=0]
        if not pairs: continue
        gains=[b[0]-a[0] for a,b in pairs]
        print(name,len(pairs), round(st.median(b[0] for a,b in pairs),4),
              round(st.median(gains),4),sum(g>0 for g in gains),
              sum(b[0]>=.4 and b[1]>=0 for a,b in pairs),
              round(max(b[0] for a,b in pairs),4))

def parse(line):
    fields=line.split()
    pss=float(fields[2].split("=")[1].split("/")[0])
    ep=float(fields[3].split("=")[1].split("/")[0])
    es=float(fields[4].split("=")[1])
    uniformity=float(fields[5].split("=")[1])
    raw=fields[6].split(";")
    assert len(raw)==10
    grid=[[tuple(map(float,arm.split("/"))) for arm in item.split(",")] for item in raw[:9]]
    assert all(len(row)==3 and all(len(v)==4 for v in row) for row in grid)
    norm=tuple(map(float,raw[9].split("=")[1].split("/")))
    b,alt,coarse=grid[4]
    result=dict(base=b[:2],alt=alt[:2],coarse=coarse[:2],norm=norm[:2],perm=b[2:],perm_norm=norm[2:])
    for j,row in enumerate(grid):
        result["shift"+str(j)]=row[0][:2]
    result["best9"]=max((row[0][:2] for row in grid),key=lambda x:x[0])
    result["perm9"]=max((row[0][2:] for row in grid),key=lambda x:x[0])
    return result,pss,es/ep if ep>0 else -1,uniformity

def main():
    data=json.loads(Path(__file__).with_name("ensayos.json").read_text(encoding="utf-8-sig"))
    for i,run in enumerate(data["tests"]):
        lines=run["out"].splitlines()
        q=[l for l in lines if l.startswith("Q ")]
        fields=dict(w.split("=",1) for w in lines[-1].split() if "=" in w)
        assert "stack" in fields and len(q)==int(fields["pss"]), (i,len(q))
        print(i+1,run["cmd"],len(q),fields["sss"],fields["attempts"],run["events"])
    for group,subset in [("target",data["tests"][:4]),("control",data["tests"][4:6]),("repeat",data["tests"][6:])]:
        obs=[parse(l) for t in subset for l in t["out"].splitlines() if l.startswith("Q ")]
        if not obs: continue
        print(group,"paired_n median median_delta better local_screen peak")
        stats([r for r,_,_,_ in obs])
        for i,key in enumerate(("pss","energy_ratio","uniformity"),1):
            vals=[r[i] for r in obs if r[0]["base"][0]>=0 and r[i]>=0]
            if vals: print(key,len(vals),round(st.median(vals),4))
if __name__=="__main__": main()
