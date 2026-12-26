"""Estimate within-symbol shifts, using no CRC decisions to select measurements."""
from itertools import combinations
from statistics import median
from pathlib import Path
import json,sys
for name in sys.argv[1:]:
    for i,s in enumerate(json.loads(Path(name+".json").read_text())["sessions"],1):
        if not s["trace"]:continue
        rows=[(r["frame"],r["delta"]+r["cp"]-r["nominal"]) for r in s["trace"] if r["delta"]!=-2147483648]
        slopes=[(y-x)*1e6/((b-a)*153600) for (a,x),(b,y) in combinations(rows,2) if abs(y-x)<400 and b-a>=50]
        print(name,i,len(rows),len(slopes),[round(v,3) for v in (min(slopes),median(slopes),max(slopes))] if slopes else None)
