"""Audit reset-level results. Each opportunity contributes at most once per branch."""
from collections import defaultdict
from pathlib import Path
import hashlib,json,sys
from collect_chip import TRACE,TOTAL,PLAN

NA=-(2**31)

def check(path,binary,diagnostic_fields=None):
    probe=Path(binary).name=="probe.bin" or diagnostic_fields is not None
    local=probe or Path(binary).name=="local.bin"
    schema=TRACE|{"stage"} if local else TRACE
    if probe: schema=schema|{"peak_start","peak_pred"}
    if diagnostic_fields: schema=schema|diagnostic_fields
    data=json.loads(Path(path).read_text())
    assert data["sha256"]==hashlib.sha256(Path(binary).read_bytes()).hexdigest()
    assert len(data["sessions"])==len(PLAN)
    for idx,s in enumerate(data["sessions"]):
        assert s["status"]=="complete" and len(s["rows"])==1
        assert s["tune_offset"]==PLAN[idx][0]
        if probe: assert s["check"] is True
        m=s["rows"][0]
        rows=s["trace"]
        assert set(m)==TOTAL and len(rows)==m["pbch_slots"]==24*(m["matches"]+m["hypothesis"])
        assert m["matches"] in (0,1) and m["hypothesis"] in (0,1) and len(rows)<=24
        assert m["pbch_captures"]==sum(r["cap"] for r in rows)
        prior=confirmed=0
        for j,r in enumerate(rows):
            assert set(r)==schema and r["k"]==j
            assert not j or r["frame"]-rows[j-1]["frame"]>=11
            assert 0<=r["try"]<(512 if probe else 128) and not r["crc"]&~r["try"]
            assert not r["valid"]&~r["crc"] and not r["confirmed"]&~(r["valid"]&prior)
            assert not r["error"]&~r["try"]
            if local:
                assert r["stage"] in range(5)
                assert (r["stage"]==4)==bool(r["try"]&8)
                assert not r["cap"] or 0<=r["elapsed"]<2**64-1
            if probe:
                assert (r["stage"]>=2)==bool(r["try"]&128)==(0<=r["peak_start"]<=640)
                assert bool(r["try"]&256)==(0<=r["peak_pred"]<=640)
                if r["stage"]==4: assert r["peak_start"]==r["pss_start"]
            if not r["cap"]: assert not r["try"]
            if r["try"]&8: assert 0<=r["pss_start"]<=640
            if r["try"]&16: assert 0<=r["predicted"]<=640 and r["refs"]>=2
            if r["try"]&32:
                assert r["try"]&16 and 18<=r["cal_used"]<=r["cal_n"]<=j and r["cal_mhz"]!=NA
            if r["try"]&64: assert 0<=r["held"]<=640 and r["refs"]>=1
            prior |= r["valid"]
            confirmed |= r["confirmed"]
        assert confirmed.bit_count()==m["confirmed"]
        for mask,key in zip(("try","crc","valid","error"),("attempts","crc","valid","decode_errors")):
            assert m[key]==sum(r[mask].bit_count() for r in rows)
        group="strict" if m["matches"] else "weak" if m["hypothesis"] else "none"
        yield group,rows,m

def score(rows,b):
    active=[r for r in rows if r["try"]&b and r["try"]&1]
    def count(k,bit,items):
        return sum(bool(r[k]&bit) for r in items)
    gap=worst=0
    for r in rows:
        gap=0 if r["confirmed"]&b else gap+1
        worst=max(worst,gap)
    return [count("try",b,rows),count("valid",b,rows),count("confirmed",b,rows),
            int(bool(rows and rows[-1]["confirmed"]&b)),len(active),count("valid",1,active),
            count("confirmed",1,active),sum(bool(r["confirmed"]&b) and not r["confirmed"]&1 for r in active),
            sum(bool(r["confirmed"]&1) and not r["confirmed"]&b for r in active),worst]

if __name__=="__main__":
    if not __debug__: raise RuntimeError("Assertions required")
    groups=defaultdict(list)
    for file in sys.argv[2:]:
        for i,(g,rows,m) in enumerate(check(file,sys.argv[1]),1):
            groups[g].append(rows)
            print(file,i,g,m["errors"],m["decode_errors"],"starts",sum(r["pss_start"]!=NA for r in rows),
                  "valid",[(r["k"]+1,r["valid"],r["confirmed"]) for r in rows if r["valid"]])
    for g,sessions in groups.items():
        print(g,len(sessions),"sessions",sum(map(len,sessions)),"slots")
        if g=="none": continue
        print("arm tries valid confirmed last paired baseValid baseConfirmed wins losses maxGaps")
        for i in range(9 if Path(sys.argv[1]).name=="probe.bin" else 7):
            a=[score(rows,1<<i) for rows in sessions]
            print(i,*[sum(col) for col in list(zip(*a))[:-1]],[row[-1] for row in a])
