"""Analyze broadcast-only SSS decisions using original float gates, never rounded ratios."""
import sys
from pathlib import Path
from collections import Counter
from statistics import median
from audit_chip import check,NA
from collect_sss import EXTRA
from collect_cross import CROSS
from replay_chip import replay

def outcome(r,p):
    if not r["cap"]: return "miss"
    if r["stage"]<2: return "pss"
    flags=r[p+"_flags"]
    if flags&28 or r[p+"_mask"]!=15 or not r[p+"_max"]: return "invalid"
    if flags&3==3: return "different" if flags&224 else "accept"
    return ["both","margin","low"][flags&3]

def validate(r):
    fields=CROSS if "dcfo" in r else EXTRA
    if r["stage"]<2:
        assert all(r[k]==0 for k in fields-{"ps"})
        return
    assert r["ps"]>=300000
    for p in ("anptubcde" if "dcfo" in r else "anpt"):
        category=outcome(r,p)
        if category=="invalid": continue
        a,b,e,rank,f=[r[p+"_"+k] for k in ("max","sec","exp","rank","flags")]
        assert 0<=b<=a<=1000001 and 0<=e<=a
        if "dcfo" in r: assert 1<=r[p+"_rival"]<=7
        if p=="a" and not r["eq"]:
            assert rank==0
            continue
        assert rank in (1,2,3) and (rank==1)==(not f&224)
        assert (rank==1 and e==a) or (rank==2 and e==b) or (rank==3 and e<=b)
        # Float decisions close to the rounded boundaries remain authoritative.
        if abs(a-400000)>1: assert bool(f&1)==(a>=400000)
        if abs(5*a-9*b)>9: assert bool(f&2)==(5*a>=9*b)
    category=outcome(r,"a")
    if category!="invalid": assert r["stage"]=={"accept":4,"different":3}.get(category,2)

def sessions(files):
    for file in files:
        cross=Path(file).stem.startswith("cross_")
        for i,(group,rows,m) in enumerate(check(file,"cross.bin" if cross else "sss.bin",CROSS if cross else EXTRA),1):
            replay(rows)
            for r in rows: validate(r)
            yield file,i,group,rows,m

def show(rows):
    print("captured",sum(r["cap"] for r in rows),"disagreements",sum(r["eq"]!=1 for r in rows if r["stage"]>=2))
    for p in "anpt":
        ok=[r for r in rows if outcome(r,p) not in ("pss","invalid","miss")]
        med=[median(r[p+"_"+k] for r in ok)/1e6 for k in ("max","sec","exp")] if ok else []
        gain=sum(outcome(r,"a")!="accept" and outcome(r,p)=="accept" for r in ok)
        loss=sum(outcome(r,"a")=="accept" and outcome(r,p)!="accept" for r in ok)
        print(p,dict(Counter(outcome(r,p) for r in rows)),med,"ranks",dict(Counter(r[p+"_rank"] for r in ok)),"gain/loss",gain,loss)
    for bit in (2,128):
        sub=[r for r in rows if r["valid"]&bit]
        print("MIB",bit,len(sub),sum(bool(r["confirmed"]&bit) for r in sub),dict(Counter(outcome(r,"a") for r in sub)))

if __name__=="__main__":
    if not __debug__: raise RuntimeError("Assertions required")
    data=list(sessions(sys.argv[1:]))
    for f,i,g,rows,m in data:
        gaps=[b["frame"]-a["frame"] for a,b in zip(rows,rows[1:])]
        print(f,i,g,m["bursts"],len(rows),median(gaps) if gaps else "-",dict(Counter(outcome(r,"a") for r in rows)),m["errors"],m["decode_errors"])
    for g in ("strict","weak","all"):
        print(g)
        show([r for _,_,group,rows,_ in data if group==g or g=="all" for r in rows])
