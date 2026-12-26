"""Print within-session summaries. Branches sharing a burst are never independent."""
from pathlib import Path
from statistics import median
import json,sys
NA=-2147483648

def show(tag):
    data=json.loads(Path(tag+".json").read_text())
    for i,s in enumerate(data["sessions"],1):
        if not s["trace"]: continue
        rows=[r for r in s["trace"] if r["cap"]]
        def describe(x):
            return [round(v,3) for v in (min(x),median(x),max(x))] if x else []
        print(tag,i,"slot",len(rows),"step",sorted(set(b["frame"]-a["frame"] for a,b in zip(rows,rows[1:]))),
              "phase",sorted({r["frame"]%4 for r in rows}),"valid",[(r["k"]+1,r["valid"]) for r in rows if r["valid"]])
        print("cp",[(r["k"]+1,r["cp"]-r["nominal"]) for r in rows if r["lock"]],
              "cpQ",describe([r["quality"]/10000 for r in rows if r["quality"]!=NA]),
              "good",sum(r["cp_ok"] for r in rows))
        print("base",rows[0]["base_mhz"]/1000,"CP Hz",describe([r["cp_mhz"]/1000 for r in rows if r["cp_mhz"]!=NA]),
              "sync Hz",describe([r["sync_mhz"]/1000 for r in rows if r["sync_mhz"]!=NA]),
              "sf0",sum(r["sf0"] for r in rows),"PLL",rows[0].get("lo_after"))
        for subset in ([r for r in rows if r["try"]==15],):
            if subset:
                print("matched",len(subset),[sum(bool(r["valid"]&b) for r in subset) for b in (1,2,4,8)])
for arg in sys.argv[1:]: show(arg)
