"""Evaluate only the eight preregistered receive-only attempts. JSON goes to stdout."""
from collections import Counter
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
from statistics import mean
import sys

from capture import ARTIFACTS, HERE, ROOT, plan, sha

sys.path.insert(0,str(ROOT))
ARMS = range(4)
BINS = (("[0,10)",0,10),("[10,20)",10,20),("[20,inf)",20,float("inf")))


def require(value, message):
    """A provenance failure invalidates the evaluation, never just one row."""
    if not value:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def timestamp(value):
    dt=datetime.fromisoformat(value)
    require(dt.utcoffset()==timedelta(0),"Non-UTC timestamp")
    return dt


def verified(directory):
    """Bind the precommitted order, immutable row journals and exact trace bytes."""
    manifest=load(directory/"manifest.json")
    protocol=load(directory/"protocol.json")
    require(sha(directory/"protocol.json")==manifest["protocol_sha256"],"Protocol hash")
    require(protocol["plan"]==plan() and len(manifest["attempts"])==8,"Attempt schedule")
    require(protocol["sha256"]=={name:sha(ROOT/name) for name in ARTIFACTS},"Campaign artifact mismatch")
    previous=timestamp(protocol["created"])
    traces=[]
    for slot,row in zip(plan(),manifest["attempts"]):
        require(all(row[k]==v for k,v in slot.items()),"Changed attempt order or command")
        require(previous<=timestamp(row["start"])<=timestamp(row["end"]),"Attempt chronology")
        previous=timestamp(row["end"])
        path=directory/slot["log"]
        require(path.resolve().parent==directory.resolve()/"logs","Unexpected trace location")
        require(row==load(path.with_suffix(".json")),"Attempt journal mismatch")
        require(row["state"] in ("technical","returned"),"Unknown capture state")
        require(row["state"]!="returned" or row["result"]=="CODIGO 0","Transport result")
        data=path.read_bytes()
        require(hashlib.sha256(data).hexdigest()==row["sha256"],"Trace hash "+slot["log"])
        traces.append((row,data))
    return traces


def outcome(a,b):
    """Wins are improvements of the second arm over the first."""
    return ("both_failure","win","loss","both_success")[2*int(a)+int(b)]


def contrast(windows,i=0,j=1):
    """Coverage is an observed denominator. Missing data never form a tie."""
    counts=dict(win=0,loss=0,both_success=0,both_failure=0,uncovered=0)
    win=Counter(counts)
    buf=Counter(counts,rejected=0)
    for w in windows:
        if w["covered"]==2:
            win[outcome(w["arms"][i]["strict"],w["arms"][j]["strict"])]+=1
        else:
            win["uncovered"]+=1
        for flags in w["flags"]:
            if "-" in flags:
                buf["uncovered"]+=1
            elif "x" in (flags[i],flags[j]):
                buf["rejected"]+=1
            else:
                buf[outcome(flags[i]=="1",flags[j]=="1")]+=1
    return dict(windows=win,buffers=buf)


def score(windows):
    """Apply the same two-decode success definition to both prespecified sets."""
    delta=[w["arms"][1]["strict"]-w["arms"][0]["strict"] for w in windows]
    return dict(n=len(delta),mean=mean(delta) if delta else None)


def cohort(windows):
    """Count window and buffer evidence separately for each clock and carrier."""
    return dict(n=len(windows),full=sum(w["covered"]==2 for w in windows),
                buffers=2*len(windows),covered=sum(w["covered"] for w in windows),
                arms=[dict(id=i,strict=sum(w["arms"][i]["strict"] for w in windows),
                           valid=sum(w["arms"][i]["valid"] for w in windows),
                           rejected=sum(f[i]=="x" for w in windows for f in w["flags"])) for i in ARMS],
                comparisons={f"{j}_vs_{i}":contrast(windows,i,j)
                             for i,j in ((0,1),(0,2),(0,3),(1,3),(2,3))})


def session(text, trial):
    """Report tracking only after the complete four-arm audit has passed."""
    import holdover
    windows=trial["windows"]
    active=[w for w in windows if w["active"]]
    covered=[w for w in active if w["covered"]==2]
    require(len(windows)==12 and windows[-1]["sec"]==60,"Incomplete tracking period")
    frozen=holdover.observations(text,True)
    points=frozen.pop("points")
    frozen["total"]=holdover.compare(points)
    frozen["bins"]={name:holdover.compare([p for p in points if lo<=p["elapsed"]<hi])
                    for name,lo,hi in BINS}
    return dict(primary=score(covered),sensitivity=score(active),
                all_windows=cohort(windows),active=cohort(active),
                activated=bool(trial["statuses"]["fit"]),
                first_active=active[0]["sec"] if active else None,
                rivals=trial["statuses"]["rival"],statuses=trial["statuses"],
                final_60s=windows[-1],holdover=frozen)


def attempt(row,data):
    """Preserve evidence of acquisition even when the rest of the session fails."""
    from analyze_adapt import rows
    from replay_recovery import replay
    report=dict(order=row["order"],channel=row["channel"],khz=row["khz"],log=row["log"],
                state="technical",source="none",pair=None,started=False,complete=False,
                confirmed=False)
    text=data.decode("utf-8",errors="replace")
    pairs=list(rows(text,"PAIR"))
    if len(pairs)==1 and pairs[0].get("acquired") in ("0","1"):
        report["pair"]=int(pairs[0]["acquired"])
        report["started"]=bool(report["pair"])
        if report["started"]:
            seeds=list(rows(text,"SEED"))
            if len(seeds)==1 and seeds[0].get("state")=="rescued":
                report["source"]="rescued"
            elif len(seeds)==1 and seeds[0].get("prior") in ("direct","chosen"):
                report["source"]=seeds[0]["prior"]
            elif any(rows(text,"GRID")):
                report["source"]="direct"
    if row["state"]!="returned":
        report["error"]=row.get("error") or row["result"] or "transport"
        return report
    try:
        require("\ufffd" not in text,"Corrupt UTF-8")
        trial=replay(text,800,grid=True,joint=True)
        if not trial["windows"]:
            report.update(state="no_acquisition",source="none")
            return report
        metrics=session(text,trial)
    except (ValueError,KeyError,IndexError,OverflowError,StopIteration) as exc:
        report["error"]=str(exc) or type(exc).__name__
        return report
    report.update(state="complete",source=trial["source"],complete=True,tracking=metrics,
                  confirmed=bool(metrics["all_windows"]["arms"][0]["strict"]))
    return report


def endpoint(tracks,key):
    """One vote per evaluable session, irrespective of its number of windows."""
    values=[t[key]["mean"] for t in tracks if t[key]["n"]]
    return dict(evaluable_sessions=len(values),windows=sum(t[key]["n"] for t in tracks),
                mean=mean(values) if values else None)


def summary(reports):
    tracks=[r["tracking"] for r in reports if r["complete"]]
    sources=Counter(dict.fromkeys(("direct","chosen","rescued","none"),0))
    sources.update(r["source"] for r in reports)
    aggregate={}
    for scope in ("all_windows","active"):
        windows=[t[scope] for t in tracks]
        aggregate[scope]={key:sum(w[key] for w in windows) for key in ("n","full","buffers","covered")}
        aggregate[scope]["arms"]=[dict(id=i,**{key:sum(w["arms"][i][key] for w in windows)
                                              for key in ("valid","strict","rejected")}) for i in ARMS]
        for unit in ("windows","buffers"):
            total=Counter()
            for w in windows:
                total.update(w["comparisons"]["1_vs_0"][unit])
            aggregate[scope]["1_vs_0_"+unit]=total
    return dict(attempts=len(reports),sources=sources,technical=sum(r["state"]=="technical" for r in reports),
                no_acquisition=sum(r["state"]=="no_acquisition" for r in reports),
                unknown_pair=sum(r["pair"] is None for r in reports),
                started=sum(r["started"] for r in reports),confirmed=sum(r["confirmed"] for r in reports),
                complete=len(tracks),activated=sum(t["activated"] for t in tracks),
                rivals=sum(t["rivals"] for t in tracks),primary=endpoint(tracks,"primary"),
                sensitivity=endpoint(tracks,"sensitivity"),tracking=aggregate,
                final_60s_strict=[sum(t["final_60s"]["arms"][i]["strict"] for t in tracks) for i in ARMS])


def evaluate(directory=HERE):
    """Refuse partial manifests. No filesystem discovery or historical pooling."""
    reports=[attempt(row,data) for row,data in verified(directory)]
    return dict(manifest_sha256=sha(directory/"manifest.json"),summary=summary(reports),
                channels={k:summary([r for r in reports if r["channel"]==k]) for k in ("A","B")},
                sessions=reports)


if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2,allow_nan=False))
