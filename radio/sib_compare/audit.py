"""Validate every pair and show stage denominators without pooling RF samples twice."""
from pathlib import Path
from collect import PLAN
import json, hashlib, sys

def audit(path, image):
    data=json.loads(Path(path).read_text())
    assert hashlib.sha256(Path(image).read_bytes()).hexdigest()==data["sha256"]
    assert len(data["sessions"])==len(PLAN)
    groups=[[],[]]
    for i,(s,config) in enumerate(zip(data["sessions"],PLAN),1):
        assert (s["offset"],s["order"])==config and s["status"]=="complete"
        assert len(s["rows"])==2
        a,b=s["rows"]
        for k in ("bursts","scheduled","pss"):
            assert a[k]==b[k]
        for label,r in zip(s["order"],s["rows"]):
            assert r["arm"]==int(label=="B")
            assert r["pss"]<=r["bursts"]<=r["scheduled"]==72
            assert r["hits40"]<=r["probes40"]<=2
            assert r["confirmed"]*2<=r["valid"]<=r["crc"]<=r["attempts"]<=6
            assert r["supported"]<=r["confirmed"]
            assert not r["cfi_cap"] or r["supported"] and r["hits40"]
            assert r["cfi_sync"]<=r["sf5_count"]<=r["timing_ok"]<=r["cfi_cap"]<=6
            for p,n,reject in [("cfi","cfi_sync","cfi_reject"),("p_cfi","p_sync","p_reject")]:
                assert sum(r[p+str(k)] for k in (1,2,3))+r[reject]==r[n]
            assert r["observed"]+r["invalid"]==r["si_attempts"]
            assert r["sib1_with_cfi"]<=r["sib1"]<=r["si_crc"]<=r["grants"]<=r["si_attempts"]<=r["timing_ok"]
            groups[r["arm"]].append(r)
            print(i,label,*(r[k] for k in "matches age_ms hits40 attempts crc confirmed cfi_cap cfi_sync si_attempts sib1 errors".split()))
    for name,rows in zip("AB",groups):
        print(name,"selected",sum(bool(r["matches"]) for r in rows),"min_stack",min(r["stack_min"] for r in rows))
        print({k:sum(r[k] for r in rows) for k in rows[0] if not k.startswith(("heap","largest","age","stack","arm")) and any(r[k] for r in rows)})
if __name__=="__main__":
    if not __debug__: raise RuntimeError("Assertions required")
    audit(*sys.argv[1:])
