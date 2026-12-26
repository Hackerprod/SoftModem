"""Independent replay of paired SF0 and SF5 timing on common physical buffers."""
from collections import Counter
import argparse
import json
import math
from pathlib import Path
import re
from statistics import median
import struct
import sys

from analyze_acquisition import ACQ, WIN, PROBES, WEAK, Trace, counts, check, reference
from analyze_adapt import rows, strict
from replay_consensus import split_seed, estimate
from replay_pair_trace import extract, choose, innovations, llround


def rounded(x):
    """Match signed C lround ties away from zero."""
    return -llround(-x) if x < 0 else llround(x)


def take(trace, tag, fields, sec, floats="", strings=""):
    """Parse profile fields without changing the earlier audit schemas."""
    r = trace.take(tag, fields, sec, (floats+" "+strings).split())
    for k in floats.split():
        r[k] = float(r[k])
        check(math.isfinite(r[k]), tag+" "+k)
    return r


def slopes(points, minimum):
    return [(y[1]-x[1])/(y[0]-x[0]) for j,y in enumerate(points)
            for x in points[:j] if y[0]-x[0] >= minimum]


class Control:
    """Reconstruct the SF0 rolling clock exclusively from accepted observations."""
    def __init__(self, seed):
        self.ppb, self.bias, self.last = seed, 0, 0
        self.points = [(0,0)]

    def predict(self, age):
        return self.bias+age*self.ppb/1000

    def update(self, sec, observations, frame):
        for r in observations:
            age = r["dt"]/(100*frame)
            check(abs(r["prediction"]-self.predict(age)) < 1e-8, "SF0 prediction")
        if not observations:
            return False
        r = observations[-1]
        obs = r["observed"]
        dt = age-self.points[-1][0]
        if dt <= 0 or abs(obs-self.predict(age)) > 4+3*dt:
            return False
        pts = self.points[-5:]+[(age,obs)]
        rates = slopes(pts,1)
        if not rates or abs(median(rates)) > 30:
            return False
        ppm = median(rates)
        self.ppb = ppm*1000
        self.bias = median(y-ppm*x for x,y in pts)
        self.points, self.last = pts, sec
        return True


class Recovery:
    """Replay the five-epoch SF5 estimator with a persistent last good fit."""
    def __init__(self):
        self.points = []
        self.active = False
        self.ppm = self.bias = 0
        self.carrier = None

    def add(self, age, phase, hz):
        p = self.points = self.points[-4:]+[(age,phase,hz)]
        if len(p) < 5:
            return "pending"
        ppm = median(slopes(p[:3],0))
        if abs(ppm)>30:
            return "range"
        bias = median(y-ppm*x for x,y,_ in p[:3])
        for j,(x,y,h) in enumerate(p):
            for t,v,f in p[:j]:
                if abs(h-f)>=7000:
                    return "delta"
                if abs((y-v)-ppm*(x-t))>=2:
                    return "pair"
        if any(abs(y-(bias+ppm*x))>=2 for x,y,_ in p[3:]):
            return "holdout"
        # The final three frequencies belong to this successful fit only.
        self.carrier = median(h for _,_,h in p[2:])
        self.active, self.ppm, self.bias = True, ppm, bias
        return "fit"

    def probe(self, r, origin, frame, control, grid=False):
        us = frame//10000
        dt = r["at"]-origin
        age = dt/(100*frame)
        sec = r["sec"]
        slot = grid_ms(sec)<=dt/(frame//10)<grid_ms(sec+1)-25 if grid else int(age)==sec
        check(dt%frame == frame//2 and slot and age==r["age"], "SF5 grid")
        check(abs(control.predict(age)-r["base"])<1e-8, "SF5 centering")
        hz = struct.unpack("f", struct.pack("f",r["hz"]))[0]
        if r["metric"] == 0:
            check(r["raw"]==r["phase"]==hz==0 and r["status"] in ("pss","none"), "no SF5")
            status = r["status"]
        else:
            phase = (r["t"]-r["at"]+r["raw"]*(us//16)-104000)/us
            check(phase==r["phase"] and r["raw"]>0 and r["metric"]>=0.4, "SF5 phase")
            if r["pci"] != r["target"]:
                self.__init__()
                status = "rival"
            elif not r["fdd"] or r["sf"]!=5:
                status = "layout"
            elif abs(hz-r["init"])>=7000:
                status = "cfo"
            else:
                status = self.add(age,phase,hz)
        check(r["status"]==status and r["count"]==len(self.points), "SF5 gate")
        check(r["active"]==self.active and abs(r["ppm"]-self.ppm)<1e-9
              and abs(r["bias"]-self.bias)<1e-8, "SF5 model")
        return status


def window(trace, sec, origin, frame, control, rec, hz, joint=False):
    """Check the timing predictions and all arms on shared captures."""
    buffers, branches = (2,4) if joint else (4,2)
    w = trace.take("WINDOW","ppb age",sec)
    check(abs(w["ppb"]-control.ppb)<=0.050001 and w["age"]==sec-control.last, "window")
    flags = []
    us = frame//10000
    last = sec*100-1
    frames = []
    for j in range(buffers):
        b = take(trace,"BUF","frame order at t request pred start cp active covered valid hz base",
                 sec,"base" if joint else "hz base","pred start cp valid hz" if joint else "pred start cp valid")
        f = b["frame"]
        check(last<f<(sec+1)*100 and b["at"]==origin+frame*f, "frame")
        if joint:
            check(not j or f-last>=4,"four-frame separation")
            check(b["order"]==(2*(sec//5-1)+j)%4,"joint rotation")
            carriers = list(map(float,b["hz"].split("/")))
            check(carriers==[hz,rec.carrier if rec.active else hz],"frozen median CFO")
        else:
            check(b["order"]==(j+sec//5-1)%2 and b["hz"]==hz,"control")
        check(b["active"]==rec.active, "activation")
        frames.append(f)
        last = f
        age = f/100
        base = control.predict(age)
        check(abs(b["base"]-base)<1e-8, "baseline")
        alt = rec.bias+rec.ppm*age if rec.active else base
        pred = [b["at"]+rounded(x*us) for x in (base,alt)]
        start = [rounded((v-b["t"])*0.064) for v in pred]
        check(pred==list(map(int,b["pred"].split("/"))) and start==list(map(int,b["start"].split("/"))), "start")
        check(b["request"]==sum(pred)//2-20*us, "midpoint")
        covered = all(0<=x<=640 for x in start)
        cp = list(map(int,b["cp"].split("/")))
        check(len(cp)==branches and b["covered"]==covered, "coverage")
        if covered:
            check(len(b["valid"])==branches and set(b["valid"])<=set("01x"), "decode flags")
            check(all((0<=v<=640)==(flag!="x") for v,flag in zip(cp,b["valid"])), "CP rejection")
        else:
            check(b["valid"]=="-"*branches and cp==[-1]*branches, "uncovered")
        flags.append(b["valid"])
    arms = []
    for i in range(branches):
        a = trace.take("ARM","id dec reject cp crc valid coherent inter neg confirmed rb ports errors",sec)
        bits = [v[i] for v in flags]
        check(a["id"]==i and a["neg"]==a["errors"]==0, "ARM errors")
        check(bits.count("1")==a["valid"] and bits.count("x")==a["reject"], "ARM flags")
        check(0<=a["valid"]<=a["crc"]<=a["dec"] and a["dec"]+a["reject"]==buffers-bits.count("-"), "ARM counts")
        passed = strict(a)
        if joint:
            passed = passed and a["crc"]==a["valid"]==a["dec"]==2
        arms.append(dict(valid=a["valid"], strict=int(passed), clean=int(passed and a["crc"]==a["valid"])))
    result = dict(sec=sec, last_at=b["at"], active=rec.active, flags=flags,
                  covered=buffers-flags.count("-"*branches), arms=arms)
    if joint:
        result.update(frames=frames, carriers=carriers)
    return result


def diagnostics(trace, candidates, events, hit, direct, pair):
    """Reconcile the sweep prefix and the original SF0 probe counters."""
    bins = {}
    acq = Counter()
    for phase in range(12):
        for parity in range(2):
            key = (phase,parity)
            b = counts(trace,"ACQ","phase parity "+ACQ)
            check((b.pop("phase"),b.pop("parity"))==key and sum(b.values())==2*b["attempts"], "ACQ")
            bins[key] = b
            acq.update(b)
            if b["none"]:
                w = counts(trace,"WIN","phase parity "+WIN)
                check((w["phase"],w["parity"])==key and w["none"]==b["none"]>=w["empty"], "WIN")
                check(all(w[k]<=w["none"]-w["empty"] for k in WIN.split()[2:]), "winner flags")
    total = counts(trace,"ACQ_TOTAL","attempts accounted")
    n = acq["attempts"]
    check(0<n<=72 and n==total["attempts"]==total["accounted"] and (direct or n==72), "sweep")
    check(n-acq["capture"]==pair["bursts"]==pair["pss"]+acq["pss_low"], "bursts")
    check(acq["sf0"]==direct and len(candidates)==acq["sf5"], "selection")
    order = [(k%12,k//12%2) for k in range(n)]
    seen = Counter()
    last = -1
    for i,c in enumerate(candidates):
        check(c["idx"]==i and last<c["burst"]<n-direct and 0<=c["pci"]<=503, "candidate")
        last = c["burst"]
        seen[order[last]] += 1
    check(all(b["attempts"]==order.count(k) and seen[k]==b["sf5"] for k,b in bins.items()), "phase")
    check(bins[order[-1]]["sf0"]==direct, "terminal")
    p = counts(trace,"PROBE_TOTAL",PROBES)
    check(p["attempts"]==p["accounted"]==sum(p[k] for k in PROBES.split()[2:-1]), "probe count")
    retries = p["attempts"]+p["budget"]-24*hit
    check(events["retry"]<=retries<=events["retry"]+events["ambiguous"], "retries")
    check(events["second_visible"]<=retries-p["budget"] and p["budget"]<=events["unconfirmed"], "budget")
    check(all(p[k]==events[k] for k in ("capture","identity","ok","outlier")), "REF")
    check(events[0]==sum(p[k] for k in WEAK.split()), "weak gates")
    end = trace.take("END","errors stack")
    check(end["errors"]==0 and end["stack"]>0, "END")
    check(trace.take("lte_joint","segment result")==dict(segment=1,result=0), "joint")
    check(trace.line=="CODIGO 0" and not list(trace.lines), "partial run")
    return p


def grid_ms(sec):
    """Map a logical label to the physical target before the SF5 offset."""
    return (sec-1)//5*5000+(300,1750,2600,4050,5000)[(sec-1)%5]


def grid_innovations(plain, obs, totals):
    """Replay SF0 gates after matching each timestamp to its measured attempt."""
    expected = [(int(r["sec"]),int(r["try"]),int(r["quality"]))
                for r in rows(plain,"PROBE") if int(r["quality"])>0]
    check(expected==[(o["sec"],o["try"],o["quality"]) for o in obs],"INNOV labels")
    refs = {int(r["sec"]):r for r in rows(plain,"REF")}
    gates = Counter()
    pending = {}
    for o in obs:
        sec, error = o["sec"],o["innovation"]
        check(error==o["observed"]-o["prediction"],"signed innovation")
        if o["quality"]==1:
            if abs(error)>=2:
                gates["innovation"]+=1
                continue
            if not o["try"]:
                pending[sec]=error
                gates["waiting"]+=1
                continue
            if sec not in pending:
                gates["no_prior"]+=1
                continue
            if abs(pending[sec]-error)>=2:
                gates["disagreement"]+=1
                continue
        ref=refs[sec]
        check(ref["status"] in ("ok","outlier") and int(ref["quality"])==o["quality"],"REF gate")
        for k,v in (("phase",o["observed"]),("predicted",o["prediction"]),("error",error)):
            check(abs(float(ref[k])-v)<=0.000050001,"REF "+k)
        gates[ref["status"]]+=1
    for key in ("innovation","waiting","no_prior","disagreement","ok","outlier"):
        check(gates[key]==totals[key],"gate "+key)


def direct_origin(record, frame, seed):
    """Check that the reported projection is the earliest rounded future frame."""
    boundary, now, steps, origin = (record[k] for k in ("boundary","now","steps","origin"))
    check(0<boundary<2**64 and 0<now<origin<2**64 and 0<=steps<2**64,"GRID range")
    period = frame*(1.0+seed*1e-9)
    expected = 0 if now<boundary else math.floor((now-boundary)/period)+1
    if boundary+llround(expected*period)<=now:
        expected += 1
    check(steps==expected and origin==boundary+llround(steps*period),"GRID projection")
    check(not steps or boundary+llround((steps-1)*period)<=now,"GRID minimality")
    return origin


def replay(text, budget_ms=650, grid=False, joint=False):
    """Reconstruct both clocks in wire order. No PBCH result enters either fit."""
    grid = grid or joint
    raw, original, seed, state, prior = split_seed(text)
    plain, candidates, choice, obs = extract(raw)
    frame, us = choice["frame_cycles"], choice["us"]
    check(frame==10000*us and us>0 and abs(original)<=30000 and abs(seed)<=30000, "clock")
    tr = Trace(plain)
    anchor = tr.take("ANCHOR","hypothesis pci delta_hz residual_us", strings=("hypothesis",)) if tr.line.startswith("ANCHOR ") else None
    pair = tr.take("PAIR","acquired bursts pss cfo ppb")
    hit = pair["acquired"]
    direct = int(hit and not anchor)
    check(hit in (0,1) and choice["count"]==len(candidates) and seed==choice["ppb"]==pair["ppb"], "PAIR")
    base = "direct" if direct else "incomplete" if pair["bursts"]!=72 else choose(candidates,original,us,frame)["state"]
    check(prior==base, "prior")
    fit = estimate(candidates,frame,us) if base in ("ambiguous","no_pair") else {}
    rescued = fit.get("status")=="unanimous"
    check(state==("rescued" if rescued else "unchanged") and seed==(fit["ppb"] if rescued else original), "seed")
    check(choice["state"]==("chosen" if rescued else prior), "decision")
    origin = choice["origin"]
    if anchor:
        d = choose(candidates,seed,us,frame,choice["now"])
        check(d["state"]=="chosen" and all(choice[k]==d[k] for k in ("first","last","origin","state")), "projection")
        a,b = candidates[d["first"]],candidates[d["last"]]
        check(anchor["hypothesis"]=="sf5_pair" and anchor["pci"]==a["pci"], "anchor")
        check(abs(anchor["delta_hz"]-(b["hz"]-a["hz"]))<1e-9 and abs(anchor["residual_us"]-d["residual_us"])<1e-9, "pair match")
        check(abs(pair["cfo"]-(a["hz"]+b["hz"])/2)<=0.051 and choice["now"]>0, "carrier")
    else:
        check(choice["state"]!="chosen" and origin==choice["now"]==0 and choice["first"]==choice["last"]==-1,"no anchor")
    if grid and direct:
        origin = direct_origin(tr.take("GRID","boundary now steps origin"), frame, seed)
    control, rec = Control(seed), Recovery()
    events, statuses = Counter(), Counter()
    windows = []
    max_cycles = 0
    center = None
    ms = 1000*us
    max_sf0 = max_pbch = warmup = attempts = 0
    if grid:
        budget_ms = 800
    refs = {int(r["sec"]):r for r in rows(plain,"REF")}
    for sec in range(1,61 if hit else 1):
        if sec%5 in (1,3):
            _,ok = reference(tr,sec,events)
            ref = refs[sec]
            observations = [o for o in obs if o["sec"]==sec]
            if grid:
                timing = tr.take("S0_TIME","target at request end cycles",sec,("at","request"))
                target = origin+grid_ms(sec)*ms
                check(target==timing["target"] and origin>0,"SF0 target")
                ats = list(map(int,timing["at"].split("/")))
                requests = list(map(int,timing["request"].split("/")))
                check(len(ats)==len(requests)==2 and ats[0]>=target,"SF0 attempts")
                check((ats[1]==requests[1]==0) or (ats[1]>ats[0] and requests[1]>requests[0]),"SF0 retry")
                end = timing["end"]
                check(0<end-requests[0]==timing["cycles"] and end<=origin+(grid_ms(sec+1)-25)*ms,"SF0 cost")
                max_sf0 = max(max_sf0,timing["cycles"])
                for at,request in zip(ats,requests):
                    if not at:
                        continue
                    attempts += 1
                    check(target<=at<=target+950*ms and (at-origin)%frame==0 and request<end,"SF0 grid")
                    pred = control.predict((at-origin)/(frame*100))
                    offset = at+rounded(pred*us)+104000-request
                    if center is None:
                        center=offset
                    check(offset==center and offset>0 and offset%us==0,"SF0 center")
                for o in observations:
                    check(o["dt"]==ats[o["try"]]-origin,"INNOV timestamp")
                if ref["status"] in ("ok","outlier"):
                    age = observations[-1]["dt"]/(100*frame)
                    check(abs(float(ref["age"])-age)<0.000500001,"REF physical age")
                    if age<1 and not ok and abs(observations[-1]["innovation"])<=4+3*age:
                        warmup += 1
            if ref["status"] in ("ok","outlier"):
                check(abs(float(ref["before"])-control.ppb)<=0.050001, "before")
                check(control.update(sec,observations,frame)==ok, "clock update")
                check(abs(float(ref["after"])-control.ppb)<=0.050001, "after")
            for o in observations:
                if not ok:
                    check(abs(control.predict(o["dt"]/(100*frame))-o["prediction"])<1e-8, "prediction")
        elif sec%5:
            r = take(tr,"S5","at t raw age phase base hz init pci target sf fdd metric status count active ppm bias",
                     sec,"age phase base hz init metric ppm bias","status")
            if sec==2:
                hz = r["init"]
                pci = anchor["pci"] if anchor else r["target"]
                if direct and not grid:
                    origin = r["at"]-rounded(r["age"]*100*frame)
            check(r["init"]==hz and 0<=pci<=503 and pci==r["target"], "reference identity")
            statuses[rec.probe(r,origin,frame,control,grid)] += 1
            timing = tr.take("S5_TIME","request end cycles budget",sec)
            request, end = timing["request"], timing["end"]
            budget = max(max_cycles,budget_ms*ms)
            limit = origin+(grid_ms(sec+1)-25 if grid else 1000*sec+975)*ms
            check(timing["budget"]==budget and limit-request>=budget, "S5 budget")
            check(0<end-request==timing["cycles"]<=budget and end<=limit, "S5 cost")
            # Receiver geometry is constant across the entire segment.
            offset = r["at"]+rounded(r["base"]*us)+104000-request
            if center is None:
                center = offset
            check(0<offset==center and offset%us==0 and abs(r["t"]-request)<ms, "S5 request")
            max_cycles = max(max_cycles,end-request)
        else:
            windows.append(window(tr,sec,origin,frame,control,rec,hz,joint))
            if grid:
                end = tr.take("PBCH_TIME","end",sec)["end"]
                elapsed = end-(origin+grid_ms(sec)*ms)
                check(0<elapsed<=275*ms,"PBCH duration")
                if joint:
                    check(elapsed<275*ms,"joint PBCH deadline")
                    windows[-1]["pbch_ms"] = elapsed/ms
                check(windows[-1]["last_at"]<=end,"PBCH end")
                max_pbch = max(max_pbch,elapsed)
    if hit:
        check(tr.take("S5_MAX","cycles")["cycles"]==max_cycles,"S5 maximum")
    totals = diagnostics(tr,candidates,events,hit,direct,pair)
    result = dict(max_ms=max_cycles/ms, seed=seed, source="rescued" if rescued else prior, statuses=statuses, windows=windows)
    if grid:
        check(attempts==totals["attempts"],"SF0 captures")
        grid_innovations(plain,obs,totals)
        result.update(max_sf0_ms=max_sf0/ms,max_pbch_ms=max_pbch/ms,warmup=warmup)
    else:
        innovations(plain,obs,totals,frame)
    return result


def joint_summary(group,w):
    """Compare timing at both carrier settings and carrier at both timings."""
    group.update(windows=1,buffers=2,covered=w["covered"],uncovered=2-w["covered"],
                 fully_covered=int(w["covered"]==2))
    group.update("buf_"+bits for bits in w["flags"])
    for i,a in enumerate(w["arms"]):
        group[f"valid{i}"] += a["valid"]
        group[f"strict{i}"] += a["strict"]
    for i,j in ((0,1),(0,2),(0,3),(1,3),(2,3)):
        delta = w["arms"][j]["strict"]-w["arms"][i]["strict"]
        group[f"window_{j}_vs_{i}_wins"] += int(delta>0)
        group[f"window_{j}_vs_{i}_losses"] += int(delta<0)
        for bits in w["flags"]:
            group[f"buffer_{j}_vs_{i}_wins"] += int(bits[j]=="1" and bits[i]=="0")
            group[f"buffer_{j}_vs_{i}_losses"] += int(bits[j]=="0" and bits[i]=="1")


def summarize(files, budget_ms=None, grid=False, joint=False):
    """Separate paired evidence by activation and account for missing coverage."""
    result = dict(files={}, excluded={}, sources=Counter(), statuses=Counter(), active=Counter(), inactive=Counter())
    for path in files:
        try:
            # Select by profile name, never infer the expected budget from telemetry.
            is_joint = joint or path.name.startswith("recovery_joint-")
            is_grid = grid or is_joint or path.name.startswith("recovery_grid-")
            expected = 800 if is_grid else (budget_ms or (800 if path.name.startswith("recovery_fast-") else 650))
            run = replay(path.read_text(encoding="utf-8-sig"), expected, is_grid, is_joint)
        except (ValueError, OSError, OverflowError, KeyError, IndexError) as error:
            result["excluded"][str(path)] = str(error)
            continue
        result["files"][str(path)] = run
        result["sources"][run["source"]] += 1
        result["statuses"].update(run["statuses"])
        for w in run["windows"]:
            group = result["active" if w["active"] else "inactive"]
            if is_joint:
                joint_summary(group,w)
                continue
            a,b = w["arms"]
            group.update(windows=1, buffers=4, covered=w["covered"], uncovered=4-w["covered"],
                         fully_covered=int(w["covered"]==4), valid0=a["valid"], valid5=b["valid"],
                         clean0=a["clean"],clean5=b["clean"],strict0=a["strict"],strict5=b["strict"],
                         window_wins=int(b["clean"]>a["clean"]),window_losses=int(a["clean"]>b["clean"]),
                         buffer_wins=w["flags"].count("01"),buffer_losses=w["flags"].count("10"))
            group.update("buf_"+v for v in w["flags"])
    return result


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--joint", action="store_true", help="Audit four timing and carrier arms")
    modes.add_argument("--grid", action="store_true", help="Audit staggered physical targets")
    modes.add_argument("--fast", action="store_true", help="Audit the 800 ms tracking profile")
    parser.add_argument("paths", nargs="*", type=Path)
    args = parser.parse_args()
    profile = "recovery_joint" if args.joint else "recovery_grid" if args.grid else "recovery_fast" if args.fast else "recovery"
    inputs = args.paths or [Path(__file__).with_name(profile+"_logs")]
    files = set()
    for arg in inputs:
        if arg.is_dir():
            prefix = arg.name[:-5] if arg.name in ("recovery_grid_logs","recovery_fast_logs","recovery_joint_logs") else profile
            files.update(arg.glob(prefix+"-*.txt"))
        else:
            files.add(arg)
    result = summarize(sorted(files),800 if args.fast or args.grid or args.joint else None,args.grid,args.joint)
    print(json.dumps(result,indent=2))
    sys.exit(0 if result["files"] and not result["excluded"] else 1)
