"""Check provenance, completeness and stage denominators for each independent series."""
from pathlib import Path
import hashlib
import json
import sys

def check(path):
    data = json.loads(path.read_text())
    images = [p.name for p in Path("bin").glob("*.bin")
              if hashlib.sha256(p.read_bytes()).hexdigest() == data["image"]]
    assert len(images) == 1, path
    rows = data["results"]
    assert data["attempts"] == len(rows) == 6
    for i,r in enumerate(rows,1):
        assert r["trial"] == i and r["status"] == "ok"
        assert r["scheduled"] == data["rounds"] * 6
        assert r["sss"] <= r["pss"] <= r["bursts"] <= r["scheduled"]
        if "weak" in r:
            assert r["weak"] + r["sss"] <= r["pss"]
            assert r["matches"] == r["strong_matches"] + r["weak_matches"]
            assert not (r["sss"] and r["weak_matches"])
        assert r["confirmed"]*2 <= r["valid"] <= r["crc"] <= r["attempts"] <= 6
        assert r["supported"] <= r["confirmed"]
        assert not r["cfi_cap"] or (r["supported"] and r["hits40"])
        assert r["cfi_sync"] <= r["sf5_count"] <= r["timing_ok"] <= r["cfi_cap"] <= 6
        for prefix, count in [("cfi","cfi_sync"),("p_cfi","p_sync")]:
            reject = "cfi_reject" if prefix == "cfi" else "p_reject"
            assert sum(r[prefix+str(v)] for v in (1,2,3)) + r[reject] == r[count]
        assert r["observed"] + r["invalid"] == r["si_attempts"]
        assert sum(r["up"+str(v)] for v in (1,2,3)) + r["wrong"] <= r["observed"]
        assert r["sib1_with_cfi"] <= r["sib1"] <= r["si_crc"] <= r["grants"] <= r["si_attempts"] <= r["timing_ok"]
        assert not r["si_attempts"] or r["regs"]
    errors = sum(r["errors"] + r["si_errors"] for r in rows)
    print("STRUCTURE OK", "INTERNAL ERRORS" if errors else "NO REPORTED ERRORS", path, images[0], {k:sum(r[k] for r in rows) for k in rows[0]
                            if not k.startswith(("heap","largest","stack")) and k not in ("trial","status","seconds") and any(r[k] for r in rows)})

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    for name in sys.argv[1:] or ["trials.json","alternate.json","weak_ready.json","stack16.json","stack16_alt.json"]:
        check(Path(name))
    if len(sys.argv) == 1:
        for name, image in (("early.json","early.bin"),("weak.json","weak.bin")):
            data = json.loads(Path(name).read_text())
            assert data["image"] == hashlib.sha256((Path("bin")/image).read_bytes()).hexdigest()
            if name == "early.json":
                assert not data["results"] and data["init_error"] == -12
            else:
                assert len(data["results"]) == 1 and data["results"][0]["status"] == "reset_or_error"
            print("INCOMPLETE",name)
