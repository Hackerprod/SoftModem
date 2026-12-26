"""Audit the four preregistered long attempts, pairing predictions within a buffer."""
from collections import Counter
from datetime import datetime, timedelta
import hashlib
import json
import math
import re
from statistics import mean
import sys

from capture import ARTIFACTS, HERE, ROOT, plan, sha

sys.path.insert(0,str(ROOT))
from analyze_adapt import strict

MILESTONES=(60,120,180)


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def utc(value):
    x=datetime.fromisoformat(value)
    check(x.utcoffset()==timedelta(0),"UTC")
    return x


def verified(directory):
    """Require original order, hashes, row journals and nonoverlapping UTC intervals."""
    protocol=load(directory/"protocol.json")
    manifest=load(directory/"manifest.json")
    check(manifest["protocol_sha256"]==sha(directory/"protocol.json"),"Protocol digest")
    check(protocol["sha256"]=={n:sha(ROOT/n) for n in ARTIFACTS},"Artifact mismatch")
    check(protocol["plan"]==plan() and len(manifest["attempts"])==4,"Schedule")
    end=utc(protocol["created"])
    for slot,row in zip(plan(),manifest["attempts"]):
        check(all(row[k]==v for k,v in slot.items()),"Command mismatch")
        check(end<=utc(row["start"])<=utc(row["end"]),"Attempt timeline")
        end=utc(row["end"])
        previous=utc(row["start"])
        check(row["state"] in ("technical","returned") and len(row["segments"])<=3,"Transport")
        for i,seg in enumerate(row["segments"],1):
            check(seg["part"]==i and previous<=utc(seg["start"])<=end,"Segment order")
            previous=utc(seg.get("end",row["end"]))
            check(utc(seg["start"])<=previous<=end,"Segment timeline")
            if row["state"]=="returned":
                check(seg["result"]=="CODIGO 0" and "end" in seg,"Segment result")
        path=directory/slot["log"]
        check(path.resolve().parent==directory.resolve()/"logs","Trace path")
        check(load(path.with_suffix(".json"))==row,"Row mismatch")
        data=path.read_bytes()
        check(hashlib.sha256(data).hexdigest()==row["sha256"],"Trace digest")
        yield row,data


class Trace:
    """Consume every record in order, without repairing partial telemetry."""
    def __init__(self,text):
        check(not re.search(r"[\x00\ufffd]|\b(LATE|DROP|withheld)\b",text),"Damaged, late, dropped or withheld")
        self.lines=iter(line.strip() for line in text.splitlines() if line.strip())
        self.advance()

    def advance(self):
        self.line=next(self.lines,"")

    def literal(self,value):
        check(self.line==value,f"Expected {value}, got {self.line}")
        self.advance()

    def read(self,tag,keys,sec=None,strings=(),floats=()):
        fields=self.line.split()
        names=(["sec"] if sec is not None else [])+keys.split()
        check(fields[:1]==[tag] and len(fields)==len(names)+1,f"Expected {tag}, got {self.line}")
        row={}
        for name,word in zip(names,fields[1:]):
            k,sep,v=word.partition("=")
            check(k==name and sep and v,f"Malformed {tag}.{name}")
            if k in strings:
                row[k]=v
            elif k in floats:
                row[k]=float(v)
                check(math.isfinite(row[k]),f"Nonfinite {tag}.{name}")
            else:
                row[k]=int(v)
        check(sec is None or row["sec"]==sec,f"{tag} order {sec}")
        self.advance()
        return row


def reference(tr,sec,ppb):
    """Check probe sequence and the clock state carried across segments."""
    probes={}
    while tr.line.startswith("PROBE "):
        p=tr.read("PROBE","try quality same sf metric second",sec,floats=("metric","second"))
        i,q=p["try"],p["quality"]
        check(i in (0,1) and i>max(probes,default=-1) and q in (-1,0,1,2),"Probe order")
        check(probes.get(0) not in (-1,2) and p["same"] in (0,1),"Probe retry")
        probes[i]=q
    detail=" status=ok " in tr.line or " status=outlier " in tr.line
    nums="age phase predicted error before after"
    r=tr.read("REF","status"+(" quality "+nums if detail else ""),sec,("status",),nums.split())
    status=r["status"]
    last=probes.get(max(probes,default=-1))
    if detail:
        check(last==r["quality"] in (1,2) and sec<=r["age"]<sec+1,"REF quality or age")
        check(abs(r["phase"]-r["predicted"]-r["error"])<0.00016,"REF residual")
        check(r["before"]==ppb and abs(r["after"])<=30000,"Clock continuity")
        if last==1:
            check(probes=={0:1,1:1} and abs(r["error"])<=2,"Weak confirmation")
        if status=="outlier":
            check(r["after"]==ppb,"Outlier changed clock")
    elif status=="identity":
        check(last==-1,"Identity")
    else:
        check(status=="unconfirmed" and last not in (-1,2),"Unexpected REF")
    return r


def numbers(pair):
    parts=pair.split("/")
    check(len(parts)==2,"Buffer pair")
    return tuple(map(int,parts))


def window(tr,sec,ppb,last):
    """Validate both predictions on the exact samples from each capture plan."""
    w=tr.read("WINDOW","ppb age",sec,floats=("ppb",))
    check(w["ppb"]==ppb and w["age"]==sec-last,"Window state")
    flags=[[],[]]
    previous=sec*100-1
    for j in range(8):
        b=tr.read("BUF","frame cap shift offset valid",sec,("shift","valid"))
        check(previous<b["frame"]<(sec+1)*100 and b["cap"]==((j^(j>>1)^(sec//5))&1),"Frame or cap")
        previous=b["frame"]
        numbers(b["shift"])
        bits=numbers(b["valid"])
        check(set(bits)<={-1,0,1},"Invalid flags")
        flags[b["cap"]].append(bits)
    plans=[]
    for cap in (0,1):
        check(len(flags[cap])==4,"Cap count")
        arms=[]
        for pred in (0,1):
            a=tr.read("ARM","cap pred dec reject cp crc valid coherent inter neg confirmed rb ports errors",sec)
            check((a["cap"],a["pred"])==(cap,pred) and a["neg"]==a["errors"]==0,"ARM identity or errors")
            v=[bits[pred] for bits in flags[cap]]
            check(v.count(1)==a["valid"] and v.count(-1)==a["reject"] and a["dec"]+a["reject"]==4,"ARM counts")
            check(0<=a["valid"]<=a["crc"]<=a["dec"] and a["confirmed"] in (0,1),"ARM CRC")
            check(0<=a["inter"]<=a["coherent"]<=max(0,a["valid"]-1) and 0<=a["cp"]<=4,"ARM coherence")
            arms.append(dict(strict=int(strict(a) and a["crc"]==a["valid"]),valid=a["valid"],
                             reject=a["reject"],bad_crc_payload=a["crc"]-a["valid"]))
        plans.append(dict(sec=sec,flags=flags[cap],arms=arms,full=all(a["reject"]==0 for a in arms)))
    return plans


def audit(text,seed=-9100):
    """A single acquisition followed by three complete consecutive segments."""
    tr=Trace(text)
    refs=[]
    plans=[[],[]]
    ppb=seed
    last=0
    for part in (1,2,3):
        tr.literal(f"SEGMENT {part}")
        if part==1:
            while re.fullmatch(r"[EI] \(\d+\) (esp_timer|phy_init|esp_sdr): .+",tr.line):
                tr.advance()
            pair=tr.read("PAIR","acquired bursts pss cfo ppb",floats=("cfo",))
            hit=pair["acquired"]
            check(hit in (0,1) and pair["ppb"]==seed and hit<=pair["pss"]<=pair["bursts"]<=72,"PAIR")
            check(hit or pair["bursts"]==72,"Short scan")
        if hit:
            for sec in range(part*60-59,part*60+1):
                if sec%5 in (1,3):
                    r=reference(tr,sec,ppb)
                    refs.append(r)
                    if r["status"]=="ok":
                        last=sec
                        ppb=r["after"]
                elif sec%5==0:
                    for cap,w in enumerate(window(tr,sec,ppb,last)):
                        plans[cap].append(w)
        end=tr.read("END","errors stack")
        check(end["errors"]==0 and end["stack"]>0,"Segment errors")
        tr.literal(f"lte_long segment={part} result=0")
        tr.literal("CODIGO 0")
        if not hit:
            break
    check(not tr.line and len(refs)==72*hit and all(len(p)==36*hit for p in plans),"Trailing or missing records")
    return (refs,plans) if hit else None


def gaps(refs):
    """Measure physical reference intervals and logical runs, including censoring."""
    accepted=[r["age"] for r in refs if r["status"]=="ok"]
    bounds=[0]+accepted+[180]
    episodes=[]
    missing=[]
    for r in refs+[None]:
        if r and r["status"]!="ok":
            missing.append(r["sec"])
        elif missing:
            episodes.append(dict(first=missing[0],last=missing[-1],count=len(missing),
                                 next_ok=r["sec"] if r else None,censored=r is None))
            missing=[]
    intervals=[y-x for x,y in zip(accepted,accepted[1:])]
    return dict(status=Counter(r["status"] for r in refs),accepted=len(accepted),
                first=accepted[0] if accepted else None,last=accepted[-1] if accepted else None,
                largest_between_ok_s=max(intervals,default=None),
                largest_including_boundaries_s=max(y-x for x,y in zip(bounds,bounds[1:])),
                terminal_gap_s=180-bounds[-2],runs=episodes,
                max_missed=max((r["count"] for r in episodes),default=0))


def continuity(windows,i):
    """Distinguish initial waiting from loss after a strict confirmation."""
    hits=[w["sec"] for w in windows if w["arms"][i]["strict"]]
    losses=[]
    start=None
    for w in windows:
        sec=w["sec"]
        if w["arms"][i]["strict"]:
            if start is not None:
                losses.append(dict(loss=start,next_strict=sec,seconds=sec-start,censored=False))
                start=None
        elif hits and sec>hits[0] and start is None:
            start=sec
    if start is not None:
        losses.append(dict(loss=start,next_strict=None,seconds=180-start,censored=True))
    milestones=[s for s in MILESTONES if s in hits]
    return dict(strict_seconds=hits,first=hits[0] if hits else None,
                initial_wait_s=hits[0] if hits else 180,initial_censored=not hits,
                milestones=milestones,sustained=len(milestones)==3,losses=losses)


def paired(windows):
    """Contrast adaptive and fixed predictions within one physical capture plan."""
    names=("both_failure","win","loss","both_success")
    wc=Counter(dict.fromkeys(names,0))
    bc=Counter(dict.fromkeys(names+("reject_fixed","reject_adaptive","reject_both"),0))
    arms=[Counter(strict=0,valid=0,reject=0,bad_crc_payload=0) for _ in range(2)]
    for w in windows:
        for i,a in enumerate(w["arms"]):
            arms[i].update(a)
        a,b=w["arms"]
        wc[names[2*a["strict"]+b["strict"]]]+=1
        for x,y in w["flags"]:
            if min(x,y)<0:
                bc["reject_both" if x==y else "reject_fixed" if x<0 else "reject_adaptive"]+=1
            else:
                bc[names[2*x+y]]+=1
    return dict(n=len(windows),arms=arms,window_outcomes=wc,buffer_outcomes=bc,
                difference=(wc["win"]-wc["loss"])/len(windows) if windows else None)


def compare(windows):
    fixed,adaptive=[continuity(windows,i) for i in (0,1)]
    return dict(full=paired([w for w in windows if w["full"]]),all=paired(windows),
                partial=paired([w for w in windows if not w["full"]]),
                fixed=fixed,adaptive=adaptive,
                lost_milestones=sorted(set(fixed["milestones"])-set(adaptive["milestones"])))


def attempt(row,data):
    """A technical failure still occupies its scheduled acquisition slot."""
    out={k:row[k] for k in ("order","channel","khz","log")}
    text=data.decode("utf-8",errors="replace")
    pairs=re.findall(r"^PAIR acquired=([01]) ",text,re.M)
    out.update(state="technical",acquired=int(pairs[0]) if len(pairs)==1 else None)
    if row["state"]!="returned":
        out["error"]=row.get("error") or "transport failure"
        return out
    try:
        result=audit(text)
        check(len(row["segments"])==(3 if result else 1),"Segment journal")
    except (ValueError,OverflowError) as exc:
        out["error"]=str(exc)
        return out
    if not result:
        out.update(state="no_acquisition")
        return out
    refs,plans=result
    out.update(state="complete",references=gaps(refs),
               cap1=compare(plans[1]),cap0=compare(plans[0]))
    return out


def summary(reports):
    complete=[r for r in reports if r["state"]=="complete"]
    totals=dict(attempts=len(reports),technical=sum(r["state"]=="technical" for r in reports),
                no_acquisition=sum(r["state"]=="no_acquisition" for r in reports),
                acquired=sum(r["acquired"]==1 for r in reports),complete=len(complete))
    robust=len(complete)>=3
    for cap in ("cap1","cap0"):
        comparisons=[r[cap] for r in complete]
        totals[cap]={}
        for mode in ("full","all"):
            rows=[c[mode] for c in comparisons]
            deltas=[r["difference"] for r in rows if r["difference"] is not None]
            robust=robust and len(deltas)==len(complete) and all(x>0 for x in deltas)
            combined=dict(evaluable=len(deltas),sessions_positive=sum(x>0 for x in deltas),
                          mean_difference=mean(deltas) if deltas else None,
                          windows=sum(r["n"] for r in rows),
                          strict=[sum(r["arms"][i]["strict"] for r in rows) for i in (0,1)])
            for key in ("window_outcomes","buffer_outcomes"):
                combined[key]=Counter()
                for r in rows:
                    combined[key].update(r[key])
            totals[cap][mode]=combined
        robust=robust and not any(c["lost_milestones"] for c in comparisons)
        for arm in ("fixed","adaptive"):
            totals[cap][arm]=dict(sustained=sum(c[arm]["sustained"] for c in comparisons),
                    by_milestone={s:sum(s in c[arm]["milestones"] for c in comparisons) for s in MILESTONES})
    totals["robust_descriptive_improvement"]=robust
    return totals


def evaluate(directory=HERE):
    """Report only the sealed manifest. No historical or synthetic trials enter."""
    reports=[attempt(row,data) for row,data in verified(directory)]
    return dict(manifest_sha256=sha(directory/"manifest.json"),summary=summary(reports),
                channels={k:summary([r for r in reports if r["channel"]==k]) for k in ("A","B")},
                sessions=reports)


if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2,allow_nan=False))
