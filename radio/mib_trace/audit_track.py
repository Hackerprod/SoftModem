"""Reconstruct the two causal clocks independently from relative counters."""
import json,sys,hashlib
from pathlib import Path
from statistics import median
from collect_track import TRACK
from collect_probe import TOTAL,PLAN
from replay_chip import nearest,NA

def verify(rows,m):
    assert len(rows)==m["pbch_slots"]==24*(m["matches"]+m["hypothesis"])
    assert len(rows)<=24 and m["pbch_captures"]==sum(r["cap"] for r in rows)
    seen=confirmed=0
    clocks=[[],[]]
    for j,r in enumerate(rows):
        assert set(r)==TRACK and r["k"]==j
        assert not j or r["frame"]-rows[j-1]["frame"]>=11
        assert 0<=r["try"]<16 and not r["crc"]&~r["try"]
        assert not r["valid"]&~r["crc"] and not r["confirmed"]&~(seen&r["valid"])
        assert not r["error"]&~r["try"]
        seen|=r["valid"]
        confirmed|=r["confirmed"]
        if not r["cap"]:
            assert r["try"]==0
            continue
        assert 0<=r["elapsed"]<2**64-1
        eligible=0<=r["peak_start"]<=640
        if eligible:
            raw=nearest(((r["peak_start"]/.064+104000)/15-15)/8)*8+15
            assert nearest((raw*15-104000)*.064)==r["peak_start"]
            edge=r["elapsed"]+15*raw-104000
        for i,p in enumerate(("raw","norm")):
            clk=clocks[i]
            assert r[p+"_refs"]==len(clk)
            stage=r[p+"_stage"]
            assert 1<=stage<=4 and (stage>=2)==eligible
            assert (stage==4)==bool(r["try"]&(1<<i))
            pred=NA
            if len(clk)>=2:
                period=median((t1-t0)/(f1-f0) for (f0,t0),(f1,t1) in zip(clk,clk[1:]))
                f,t=clk[-1]
                pred=nearest((period*(r["frame"]-f)-(r["elapsed"]-t))*.064)
            assert r[p+"_pred"]==pred,(j,p,r[p+"_pred"],pred)
            assert (0<=pred<=640)==bool(r["try"]&(4<<i))
            if stage==4: clk.append((r["frame"],edge))
        # A common window must produce identical CRC and valid bits, not necessarily confirmation.
        for b in (1,4):
            if r["try"]&(3*b)==3*b and (b==1 or r["raw_pred"]==r["norm_pred"]):
                for k in ("crc","valid","error"): assert bool(r[k]&b)==bool(r[k]&(2*b))
    assert m["confirmed"]==confirmed.bit_count()
    for k,l in zip(("try","crc","valid","error"),("attempts","crc","valid","decode_errors")):
        assert m[l]==sum(r[k].bit_count() for r in rows)

def read(file):
    data=json.loads(Path(file).read_text())
    assert data["sha256"]==hashlib.sha256(Path("track.bin").read_bytes()).hexdigest()
    offsets={"alt_track.json":(20,-229980)*3,"legacy_track.json":(16000,16020)*3}.get(Path(file).name,tuple(t for t,_ in PLAN))
    assert len(data["sessions"])==len(offsets)
    for i,s in enumerate(data["sessions"]):
        assert s["status"]=="complete" and s["check"] and s["tune_offset"]==offsets[i]
        assert len(s["rows"])==1
        m=s["rows"][0]
        assert set(m)==TOTAL
        verify(s["trace"],m)
        g="strict" if m["matches"] else "weak" if m["hypothesis"] else "none"
        yield i+1,g,s["trace"],dict(m,tune=s["tune_offset"])

def counts(rows,key):
    return [sum(bool(r[key]&(1<<i)) for r in rows) for i in range(4)]

def gap(rows,i):
    longest=streak=0
    for r in rows:
        streak=0 if r["confirmed"]&(1<<i) else streak+1
        longest=max(longest,streak)
    return longest

def summary(data):
    rows=[r for _,_,rs,_ in data for r in rs]
    print(len(data),"sessions",len(rows),"slots")
    for k in ("try","valid","confirmed"):
        print(k,counts(rows,k))
    print("sessions with confirmation",[sum(counts(rs,"confirmed")[i]>0 for _,_,rs,_ in data) for i in range(4)])
    print("last",counts([rs[-1] for _,_,rs,_ in data if rs],"confirmed"))
    for b in (1,4):
        common=[r for r in rows if r["try"]&(3*b)==3*b]
        print("paired",b,len(common),counts(common,"valid"),counts(common,"confirmed"))
        for k in ("valid","confirmed"):
            print(k,"normalized only, raw only",[sum(r[k]&(3*b)==mask for r in rows) for mask in (2*b,b)])
    print("without current reference",[sum(bool(r["confirmed"]&(4<<i)) and not r["try"]&(1<<i) for r in rows) for i in (0,1)])

def table(data):
    for i,g,rows,m in data:
        gaps=[b["frame"]-a["frame"] for a,b in zip(rows,rows[1:])]
        def pack(v):
            return "/".join(map(str,v)) if rows else "-"
        print("|"+"|".join(map(str,[i,g,m["tune"],m["bursts"],m["pss"],m["pbch_captures"],median(gaps) if gaps else "-",
              pack(counts(rows,"try")),pack(counts(rows,"valid")),pack(counts(rows,"confirmed")),
              pack(counts(rows[-1:],"confirmed")),pack([gap(rows,j) for j in range(4)]),m["errors"]+m["decode_errors"]]))+"|")

if __name__=="__main__":
    if not __debug__: raise RuntimeError("Assertions required")
    all_data=[]
    for f in sys.argv[1:]:
        batch=list(read(f))
        print(f)
        table(batch)
        summary([s for s in batch if s[1]=="strict"])
        all_data+=batch
    for group in ("strict","weak"):
        print(group)
        summary([s for s in all_data if s[1]==group])
