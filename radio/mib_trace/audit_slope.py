"""Validate per-opportunity diagnostics and print separate matched denominators."""
from pathlib import Path
import hashlib,json,sys
from statistics import median
from collect_slope import TRACE,TOTAL

NA=-2147483648
def split(rows):
    return [(sum(bool(r["valid"]&b) for r in rows),sum(bool(r["try"]&b) for r in rows)) for b in (1,2,4,8,16,32,64)]

def report(rows):
    for name,sub in (("lock",[r for r in rows if r["lock"]]),("fallback",[r for r in rows if not r["lock"]]),
                     ("sf0",[r for r in rows if r["sf0"]]),("cp_ok",[r for r in rows if r["cp_ok"]])):
        print(name,len(sub),split(sub))
    for name,fn in (("cp_offset",lambda r:r["cp"]-r["nominal"] if r["lock"] else NA),
                    ("cp_quality",lambda r:r["quality"]/10000 if r["quality"]!=NA else NA),
                    ("cp_residual_hz",lambda r:((r["cp_mhz"]-r["base_mhz"]+7500000)%15000000-7500000)/1000 if r["cp_ok"] else NA),
                    ("crs_coherence",lambda r:r["coherence"]/10000 if r["sf0"] else NA),
                    ("crs_delta",lambda r:r["delta"] if r["sf0"] else NA)):
        values=[fn(r) for r in rows if fn(r)!=NA]
        if values: print(name,len(values),min(values),median(values),max(values))

def audit(path,binfile):
    data=json.loads(Path(path).read_text())
    assert data["sha256"]==hashlib.sha256(Path(binfile).read_bytes()).hexdigest()
    assert len(data["sessions"])==6
    allrows=[]
    for i,s in enumerate(data["sessions"],1):
        assert s["status"]=="complete"
        t,=s["rows"]
        assert set(t)==TOTAL
        rows=s["trace"]
        assert len(rows)==t["pbch_slots"]==24*(t["matches"]+t["hypothesis"])
        assert t["matches"]==t["direct"]+t["anchor"]
        assert t["pbch_captures"]==sum(r["cap"] for r in rows)
        pair=0
        for j,r in enumerate(rows):
            assert set(r)==TRACE and r["k"]==j
            assert not j or r["frame"]>rows[j-1]["frame"]
            assert not r["valid"]&~r["crc"] and not r["crc"]&~r["try"]
            assert not r["confirmed"]&~r["valid"] and r["try"]<128
            assert (r["try"]&96) in (0,96)
            assert (r["try"]&24) in (0,24)
            if r["try"]&96: assert r["shift0"]>0 and j>0
            if r["try"]&24: assert r["shift"]>0 and j>0
            if j: assert r["frame"]-rows[j-1]["frame"]>=11
            if r["try"] & 12:
                assert any(q["lock"] and q["cp"]-q["nominal"]==r["seed_delta"]!=0 for q in rows[:j])
            assert not r["cp_ok"] or r["quality"]>=3600
            if r["confirmed"]:
                assert any(q["valid"] & r["confirmed"] for q in rows[:j])
            pair |= r["confirmed"]
        assert t["confirmed"]==pair.bit_count()
        for k,l in (("try","attempts"),("crc","crc"),("valid","valid"),("error","decode_errors")):
            assert t[l]==sum(r[k].bit_count() for r in rows)
        print(i,t["bursts"],t["hits40"],split(rows),"valid",[(r["k"]+1,r["valid"]) for r in rows if r["valid"]],"pair",pair,"errors",t["errors"],t["decode_errors"])
        allrows.extend(r for r in rows if r["cap"])
    print("count",len(allrows),split(allrows))
    report(allrows)
if __name__=="__main__":
    if not __debug__: raise RuntimeError("Assertions required")
    audit(*sys.argv[1:])




