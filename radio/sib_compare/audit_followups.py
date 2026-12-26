"""Count completed sessions, raw opportunities, and controls for both follow-ups."""
from pathlib import Path
import hashlib, json, sys
import age_collect, dual_collect

def check(name,plan):
    data=json.loads(Path(name+"_results.json").read_text())
    variant = "dual" if name.startswith("replica") else name
    assert hashlib.sha256(Path(variant+".bin").read_bytes()).hexdigest()==data["sha256"]
    assert len(data["sessions"])==len(plan)
    grouped={}
    for i,(s,(offset,order)) in enumerate(zip(data["sessions"],plan),1):
        assert (s["offset"],s["order"],s["status"])==(offset,order,"complete")
        r,=s["rows"]
        assert r["arm"]==1 and r["pss"]<=r["bursts"]<=72
        if order=="BD" or not r["direct"]:
            assert r["bursts"]+r["errors"]>=72
        assert r["direct"]+r["anchor"]==r["matches"] and r["consensus"]<=r["anchor"]
        assert r["hits40"]<=r["probes40"]<=2*r["matches"]
        assert 2*r["confirmed"]<=r["valid"]<=r["crc"]<=r["attempts"]<=6*r["matches"]
        assert r["supported"]<=r["confirmed"]
        if variant=="dual":
            assert r["pbch_captures"]==r["attempts"]+r["nm_reject"]==r["mc_attempts"]+r["mc_reject"]
            assert 2*r["mc_confirmed"]<=r["mc_valid"]<=r["mc_crc"]<=r["mc_attempts"]<=6*r["matches"]
            assert r["mc_supported"]<=r["mc_confirmed"]
            assert r["si_source"]==(2 if r["mc_supported"] else 1 if r["supported"] else 0) * int(bool(r["hits40"]))
        if variant=="extended":
            bits=[r[x+"_mask"] for x in ("cap","try","crc","valid")]
            counts=[r[x] for x in ("pbch_captures","mc_attempts","mc_crc","mc_valid")]
            assert all(0<=b<2**24 and b.bit_count()==n for b,n in zip(bits,counts))
            assert all(a&b==b for a,b in zip(bits,bits[1:]))
            assert r["pbch_captures"]==r["mc_attempts"]+r["mc_reject"]<=24*r["matches"]
            assert 2*r["mc_confirmed"]<=r["mc_valid"] and r["mc_supported"]<=r["mc_confirmed"]
            assert r["si_source"]==2*int(bool(r["hits40"] and r["mc_supported"]))
            print("MC valid opportunities", [j+1 for j in range(24) if bits[-1] & (1<<j)])
        assert not r["cfi_cap"] or r["hits40"] and (r["supported"] or r.get("mc_supported"))
        assert r["cfi_sync"]<=r["sf5_count"]<=r["timing_ok"]<=r["cfi_cap"]<=6
        assert r["cfi_sync"]==r["cfi1"]+r["cfi2"]+r["cfi3"]+r["cfi_reject"]
        assert r["sib1_with_cfi"]<=r["sib1"]<=r["si_crc"]<=r["grants"]<=r["si_attempts"]<=r["timing_ok"]
        assert r["observed"]+r["invalid"]==r["si_attempts"]
        grouped.setdefault(order,[]).append(r)
        print(i,offset,order,*(r[k] for k in "bursts matches age_ms probe2_ms pbch_ms attempts crc confirmed cfi_cap errors".split()))
    for label,rows in grouped.items():
        print(label,{k:sum(r[k] for r in rows) for k in rows[0] if not k.endswith("_mask") and not k.startswith(("heap","largest","age","probe2","pbch_ms","stack","arm")) and any(r[k] for r in rows)})
if __name__=="__main__":
    if not __debug__: raise RuntimeError("Assertions required")
    for name in sys.argv[1:] or ["age","dual","replica1","replica2","extended"]:
        check(name,age_collect.PLAN if name=="age" else dual_collect.PLAN)
