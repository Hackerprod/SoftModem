"""Cross-check coverage, stages and paired results separately by selection quality."""
from collections import Counter
from statistics import median
from audit_chip import check,NA
from replay_chip import replay
import sys

def stats(name,group,sessions):
    rows=[r for a in sessions for r in a]
    gaps=[b["frame"]-a["frame"] for sess in sessions for a,b in zip(sess,sess[1:])]
    p=[r for r in rows if r.get("peak_pred",NA)!=NA and r.get("peak_start",NA)!=NA]
    print(name,group,len(sessions),len(rows),"valid",sum(bool(r["valid"]) for r in rows),
          "confirmed sessions",sum(any(r["confirmed"] for r in s) for s in sessions),
          "median gap",median(gaps) if gaps else None,
          "stages",dict(Counter(r.get("stage") for r in rows)),
          "missing",sum(r["elapsed"]==NA for r in rows),
          "cal pre max",max((r["cal_n"] for r in rows),default=0))
    if p:
        print("shared peak observations",len(p),"median absolute differences from peak in samples",
              [(key,median(abs(r[key]-r["peak_start"]) for r in p)) for key in ("nominal","peak_pred")])

def main(names):
    for name in names:
        selections=[]
        for path in (name+"_a.json",name+"_b.json"):
            for group,rows,m in check(path,name+".bin"):
                replay(rows)
                selections.append((group,rows))
        for g in ("strict","weak","none"):
            stats(name,g,[rows for cls,rows in selections if cls==g])
        stats(name,"total",[rows for _,rows in selections])

if __name__=="__main__":
    if not __debug__: raise RuntimeError("Assertions required")
    main(sys.argv[1:])
