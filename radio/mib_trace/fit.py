"""Reproduce exploratory fit on repeated apparent symbol classes only."""
from pathlib import Path
from itertools import combinations
from statistics import median
import json
rows=json.loads(Path("timing.json").read_text())["sessions"][2]["trace"]
y=[(r["frame"],r["delta"]+r["cp"]-r["nominal"]) for r in rows if r["delta"]!=-2147483648]
slopes=[(b-a)*100/(t-s) for (s,a),(t,b) in combinations(y,2) if round(a/1096)==round(b/1096)]
print(len(y),len(slopes),median(slopes),median(slopes)/15.36)
