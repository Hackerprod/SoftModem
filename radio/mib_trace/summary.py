"""Recompute session and shared-capture counts, without treating repeated decodes as new data."""
from pathlib import Path
from collections import Counter
from statistics import median
import json,sys

def summary(name):
    data=json.loads(Path(name+".json").read_text())
    out=[]
    for group in ("strict","weak","none"):
        ss=[s for s in data["sessions"] if s["rows"] and ("strict" if s["rows"][0]["matches"] else "weak" if s["rows"][0].get("hypothesis") else "none")==group]
        if not ss:continue
        rows=[r for s in ss for r in s["trace"] if r["cap"]]
        print(name,group,len(ss),"bursts",sum(s["rows"][0]["bursts"] for s in ss),
              "PBCH",len(rows),"locked",sum(r["lock"] for r in rows),"CP ok",sum(r["cp_ok"] for r in rows),
              "unique valid",sum(bool(r["valid"]) for r in rows),"confirmed sessions",sum(bool(s["rows"][0]["confirmed"]) for s in ss))
        out.extend(rows)
    return out

if __name__=="__main__":
    rows=[]
    for name in sys.argv[1:]: rows.extend(summary(name))
    for name,sub in [("all",rows),("valid",[r for r in rows if r["valid"]])]:
        print(name,len(sub),"locked",sum(r["lock"] for r in sub),"sf0",sum(r["sf0"] for r in sub))
        for field in ("quality","cp_mhz","sync_mhz"):
            x=[r[field] for r in sub if r[field]!=-2147483648]
            if x: print(field,len(x),min(x),median(x),max(x))
