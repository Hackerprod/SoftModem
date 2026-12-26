"""Offline diagnostic of the sealed four-attempt campaign. No device access."""
import csv
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
LONG=HERE.parent
sys.path.insert(0,str(LONG))
import evaluate
from analyze_adapt import rows
from capture import sha


def require(ok,message):
    if not ok:
        raise ValueError(message)


def starts(slot,text):
    """Reproduce lround with half ties away from zero before comparing flags."""
    for b in rows(text,"BUF"):
        sec,cap,frame,offset=(int(b[k]) for k in ("sec","cap","frame","offset"))
        for pred,(shift,flag) in enumerate(zip(map(int,b["shift"].split("/")),map(int,b["valid"].split("/")))):
            x=(shift-offset)*0.064
            start=math.floor(x+0.5) if x>=0 else math.ceil(x-0.5)
            yield dict(session=slot["order"],sec=sec,cap=cap,frame=frame,pred=pred,
                       shift=shift,offset=offset,start=start,outside=int(not 0<=start<=640),
                       reject=int(flag==-1),valid=int(flag==1))


def detail(slot,data):
    """Derive coverage and loss independently for every session, cap and predictor."""
    text=data.decode("utf-8")
    refs,plans=evaluate.audit(text)
    status={r["sec"]:r["status"]=="ok" for r in refs}
    raw={(int(a["sec"]),int(a["cap"]),int(a["pred"])):a for a in rows(text,"ARM")}
    require(len(raw)==144 and len(status)==72,"Incomplete telemetry")
    starts_by_arm={}
    for r in starts(slot,text):
        starts_by_arm.setdefault((r["sec"],r["cap"],r["pred"]),[]).append(r)
    output=[]
    for cap,plan in enumerate(plans):
        for pred in (0,1):
            previous=None
            ever=False
            for w in plan:
                sec=w["sec"]
                arm=w["arms"][pred]
                a=raw[sec,cap,pred]
                dec,crc,valid,reject=[int(a[k]) for k in ("dec","crc","valid","reject")]
                success=arm["strict"]
                probes=starts_by_arm[sec,cap,pred]
                require(len(probes)==4,"Four physical buffers per arm")
                require(0<=valid<=crc<=dec==4-reject,"Accounting")
                output.append(dict(session=slot["order"],channel=slot["channel"],sec=sec,
                    segment=(sec-1)//60+1,cap=cap,pred=pred,
                    ref_ok_minus4=int(status[sec-4]),ref_ok_minus2=int(status[sec-2]),
                    ref_ok_count=int(status[sec-4])+int(status[sec-2]),
                    own_full=int(reject==0),both_full=int(w["full"]),
                    outside=sum(r["outside"] for r in probes),
                    explained=sum(r["outside"] and r["reject"] for r in probes),
                    reject=reject,dec=dec,crc=crc,valid=valid,
                    dec_minus_crc=dec-crc,crc_minus_valid=crc-valid,
                    insufficient=int(valid<2),coherent=int(a["coherent"]),inter=int(a["inter"]),
                    confirmed=int(a["confirmed"]),strict=success,previous_strict=previous,
                    loss=int(previous==1 and not success),first_success=int(not ever and success),
                    recovery=int(ever and previous==0 and success)))
                ever=ever or bool(success)
                previous=success
    return output


def counts(group):
    """Counts of windows and of individual decode outcomes have distinct units."""
    fields=("own_full","both_full","outside","explained","reject","dec","crc","valid","dec_minus_crc",
            "crc_minus_valid","insufficient","strict","loss","first_success","recovery")
    return dict(windows=len(group),**{k:sum(r[k] for r in group) for k in fields})


def branch(group):
    """Use logical five-second ticks. A terminal run is right censored at 180."""
    require([r["sec"] for r in group]==list(range(5,181,5)),"Broken history")
    failed=[r for r in group if not r["strict"]]
    first_loss=next((r for r in group if r["loss"]),None)
    suffix=[]
    for r in reversed(group):
        if r["strict"]:
            break
        suffix.append(r)
    terminal=None
    if suffix:
        start=suffix[-1]
        terminal=dict(start=start["sec"],end=180,censored=True,
                      elapsed_s=180-start["sec"],after_success=start["previous_strict"]==1,
                      counts=counts(suffix),references_ok=sum(r["ref_ok_count"] for r in suffix))
    return dict(counts=counts(group),first_failed_window=failed[0] if failed else None,
                first_loss_after_success=first_loss,terminal=terminal,
                by_ref_ok={n:counts([r for r in group if r["ref_ok_count"]==n]) for n in range(3)},
                by_previous={str(p):counts([r for r in group if r["previous_strict"]==p])
                             for p in (None,0,1)})


def write_table(name,records):
    with (HERE/name).open("w",encoding="utf-8",newline="") as out:
        writer=csv.DictWriter(out,fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def run():
    """Verify the original evaluator and sealed journals before producing tables."""
    evidence=list(evaluate.verified(LONG))
    reports=[evaluate.attempt(slot,data) for slot,data in evidence]
    require([r["state"] for r in reports]==["no_acquisition"]+["complete"]*3,"Unexpected campaign")
    require(json.loads(json.dumps(evaluate.evaluate(LONG)))==evaluate.load(LONG/"results.json"),
            "Published report differs from replay")
    arms=[]
    sessions={}
    for slot,data in evidence[1:]:
        records=detail(slot,data)
        arms.extend(records)
        sessions[slot["order"]]={}
        for cap in (0,1):
            for pred in (0,1):
                group=[r for r in records if (r["cap"],r["pred"])==(cap,pred)]
                sessions[slot["order"]][f"cap{cap}_pred{pred}"]=branch(group)
    windows=[{k:r[k] for k in ("session","channel","sec","segment","ref_ok_minus4",
                               "ref_ok_minus2","ref_ok_count")} for r in arms if r["cap"]==r["pred"]==0]
    require(len(windows)==108 and len(arms)==432 and sum(r["ref_ok_count"] for r in windows)==164,"Totals")
    probes=[p for slot,data in evidence[1:] for p in starts(slot,data.decode("utf-8"))]
    coverage=dict(predictor_buffers=len(probes),rejected=sum(p["reject"] for p in probes),
                  explained=sum(p["reject"] and p["outside"] for p in probes),
                  false_positive=sum(p["outside"] and not p["reject"] for p in probes),
                  false_negative=sum(p["reject"] and not p["outside"] for p in probes))
    require(len(probes)==4*len(arms),"Buffer accounting")
    write_table("starts.csv",probes)
    write_table("arms.csv",arms)
    write_table("windows.csv",windows)
    result=dict(manifest_sha256=sha(LONG/"manifest.json"),evaluate_sha256=sha(LONG/"evaluate.py"),
                script_sha256=sha(Path(__file__)),windows=len(windows),arms=len(arms),
                attempts=[{k:r[k] for k in ("order","channel","state","acquired")} for r in reports],
                sessions=sessions,coverage=coverage,totals=counts(arms))
    (HERE/"diagnostic.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(f"PASS {len(evidence)} attempts, {len(windows)} windows, {len(arms)} ARM records")


if __name__=="__main__":
    run()
