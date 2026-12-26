"""Summarize the independent sessions without duplicating decoder branches."""
from audit_chip import check,score,NA
from statistics import median
from collections import Counter
from replay_chip import replay
import sys

def summarize(binary,paths):
    for path in paths:
        for i,(group,rows,m) in enumerate(check(path,binary),1):
            replay(rows)
            gaps=[v["frame"]-u["frame"] for u,v in zip(rows,rows[1:])]
            stages=Counter(r.get("stage") for r in rows)
            scores=[score(rows,1<<b) for b in range(9 if binary=="probe.bin" else 7)]
            def pack(index):
                return "/".join(str(s[index]) for s in scores) if rows else "-"
            cells=[path[:-5],i,group,m["bursts"],m["pbch_captures"],median(gaps) if gaps else "-",
                   sum(r["elapsed"]==NA for r in rows),"/".join(str(stages[n]) for n in range(1,5)) if "local" in path or "probe" in path else "-",
                   pack(0),pack(1),pack(2),pack(3),m["errors"]+m["decode_errors"]]
            print("|"+"|".join(map(str,cells))+"|")

if __name__=="__main__":
    if not __debug__: raise RuntimeError("Assertions required")
    summarize(sys.argv[1],sys.argv[2:])
