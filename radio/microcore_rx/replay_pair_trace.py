"""Replay passive pair diagnostics without changing the physical receiver."""
from collections import Counter
import json
import math
from pathlib import Path
from statistics import median
import struct
import sys

from analyze_acquisition import audit, check
from analyze_adapt import rows

FIELDS = {
    "CAND": "idx burst boundary pci hz",
    "CHOICE": "count ppb us frame_cycles state first last now origin",
    "INNOV": "sec try quality dt observed prediction innovation",
}


def record(line):
    """Require an intact record, restoring the actual binary32 CFO sample."""
    tag, *tokens = line.split()
    names = FIELDS[tag].split()
    check(len(tokens) == len(names), tag)
    result = {}
    for name, token in zip(names, tokens):
        k, _, value = token.partition("=")
        check(k == name and value, f"{tag}.{name}")
        if name == "state":
            result[name] = value
        elif name in ("hz", "observed", "prediction", "innovation"):
            x = float(value)
            check(math.isfinite(x), name)
            if name == "hz":
                check(abs(x) <= 50000, name)
                x = struct.unpack("f", struct.pack("f", x))[0]
            result[name] = x
        else:
            result[name] = int(value)
    return result


def extract(text):
    """Only remove the contiguous diagnostic block immediately before ACQ."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    stop = next((i for i, line in enumerate(lines) if line.startswith("ACQ ")), len(lines))
    index = stop
    while index and lines[index-1].split()[0] in FIELDS:
        index -= 1
    block = lines[index:stop]
    tags = [line.split()[0] for line in block]
    n = tags.count("CAND")
    check(tags == ["CAND"]*n + ["CHOICE"] + ["INNOV"]*tags.count("INNOV"), "trace order")
    plain = "\n".join(lines[:index]+lines[stop:])
    return plain, [record(s) for s in block[:n]], record(block[n]), [record(s) for s in block[n+1:]]


def llround(x):
    """C llround for the nonnegative durations used here, including half ties."""
    whole = math.floor(x)
    return whole + int(x-whole >= 0.5)


def choose(candidates, ppb, us, frame, now=None):
    """Replay all pairs in firmware order. Count only the first failure per pair."""
    result = dict(state="no_pair", first=-1, last=-1, origin=0, pairs=Counter())
    period = frame*(1.0+ppb*1e-9)
    matches = {}
    members = set()
    for j, b in enumerate(candidates):
        for i in range(j):
            a = candidates[i]
            delta = b["boundary"]-a["boundary"]
            hz = b["hz"]-a["hz"]
            if a["pci"] != b["pci"]:
                reason = "pci"
            elif abs(hz) >= 7000:
                reason = "cfo"
            elif delta <= 0:
                reason = "order"
            else:
                n = llround(delta/frame)
                residual = delta-n*period
                if n == 0:
                    reason = "same_frame"
                elif abs(residual) >= 2*us:
                    reason = "residual"
                else:
                    reason = "match"
                    matches[i,j] = residual/us
                    members.update((i,j))
            result["pairs"][reason] += 1
    if not matches:
        return result
    # Conflicts count only rejected edges between participating candidates.
    result["conflicts"] = len(members)*(len(members)-1)//2-len(matches)
    if result["conflicts"]:
        result["state"] = "ambiguous"
        return result
    i, j = next(reversed(matches))
    result.update(state="chosen", first=i, last=j, residual_us=matches[i,j])
    if now is not None:
        boundary = candidates[j]["boundary"]
        steps = 0 if now < boundary else math.floor((now-boundary)/period)+1
        origin = boundary+llround(steps*period)
        if origin <= now:
            origin = boundary+llround((steps+1)*period)
        result["origin"] = origin
    return result


def innovations(plain, observations, totals, frame):
    """Replay the weak gate before any robust fit, including rejected references."""
    expected = [(int(r["sec"]), int(r["try"]), int(r["quality"]))
                for r in rows(plain, "PROBE") if int(r["quality"]) > 0]
    check(expected == [(r["sec"],r["try"],r["quality"]) for r in observations], "INNOV sequence")
    refs = {int(r["sec"]):r for r in rows(plain, "REF")}
    pending = {}
    gates = Counter()
    last = 0
    for r in observations:
        sec, dt = r["sec"], r["dt"]
        check(dt > last and dt >= sec*100*frame and dt % frame == 0, "INNOV dt")
        last = dt
        error = r["innovation"]
        check(error == r["observed"]-r["prediction"], "INNOV sign or magnitude")
        if r["quality"] == 1:
            if abs(error) >= 2:
                gates["innovation"] += 1
                continue
            if not r["try"]:
                pending[sec] = error
                gates["waiting"] += 1
                continue
            if sec not in pending:
                gates["no_prior"] += 1
                continue
            if abs(pending[sec]-error) >= 2:
                gates["disagreement"] += 1
                continue
        ref = refs[sec]
        check(ref["status"] in ("ok","outlier") and int(ref["quality"]) == r["quality"], "REF gate")
        for key, observed in (("phase",r["observed"]),("predicted",r["prediction"]),("error",error)):
            check(abs(float(ref[key])-observed) <= 0.000050001, "REF "+key)
        gates[ref["status"]] += 1
    for k in ("innovation","waiting","no_prior","disagreement","ok","outlier"):
        check(gates[k] == totals[k], "gate count "+k)
    return gates


def replay(text):
    """Audit the underlying trial first, then cross-check the independent trace."""
    plain, candidates, choice, observations = extract(text)
    trial = audit(plain)
    ppb, us, frame = (choice[k] for k in ("ppb","us","frame_cycles"))
    pair = next(rows(plain, "PAIR"))
    check(ppb == int(pair["ppb"]) and abs(ppb) <= 30000 and us > 0 and frame == 10000*us, "clock")
    acq = trial["ACQ"]
    check(len(candidates) == choice["count"] == acq["sf5"], "candidate count")
    buckets = Counter()
    previous = -1
    for i, c in enumerate(candidates):
        burst = c["burst"]
        check(c["idx"] == i and previous < burst < acq["attempts"]-acq["sf0"], "candidate indices")
        check(0 < c["boundary"] < 2**64 and 0 <= c["pci"] <= 503, "candidate range")
        previous = burst
        buckets[burst%12,(burst//12)%2] += 1
    for r in rows(plain, "ACQ"):
        check(buckets[int(r["phase"]),int(r["parity"])] == int(r["sf5"]), "candidate phase")
    check(0 <= choice["now"] < 2**64 and 0 <= choice["origin"] < 2**64, "timer range")
    offline = {}
    if acq["sf0"] or acq["capture"] or acq["attempts"] != 72:
        state = "direct" if acq["sf0"] else "incomplete"
        decision = dict(state=state, first=-1, last=-1, origin=0, pairs=Counter())
    else:
        decision = choose(candidates, ppb, us, frame, choice["now"])
        for label, seed in (("zero",0), ("inverse",-ppb)):
            alternate = choose(candidates, seed, us, frame)
            offline[label] = {k:alternate[k] for k in ("state","first","last","pairs")}
    for key in ("state","first","last","origin"):
        check(decision[key] == choice[key], "CHOICE "+key)
    chosen = decision["state"] == "chosen"
    check(chosen == bool(trial["anchor"]) == bool(choice["now"]), "ANCHOR/CHOICE")
    if chosen:
        a, b = candidates[choice["first"]], candidates[choice["last"]]
        anchor = trial["anchor"]
        check(anchor["pci"] == b["pci"] and abs(anchor["delta_hz"]-(b["hz"]-a["hz"])) < 1e-9, "ANCHOR PCI/CFO")
        check(abs(anchor["residual_us"]-decision["residual_us"]) < 1e-9, "ANCHOR residual")
        check(abs(float(pair["cfo"])-(a["hz"]+b["hz"])/2) <= 0.051, "PAIR CFO")
    gates = innovations(plain, observations, trial["PROBE_TOTAL"], frame)
    return dict(decision=decision, offline=offline, gates=gates, observations=observations,
                confirmed_windows=trial["confirmed_windows"])


def summarize(files):
    """Keep invalid runs out of all totals and separate offline comparisons."""
    result = dict(files={}, excluded={}, states=Counter(), pairs=Counter(), gates=Counter(),
                  offline={k: Counter() for k in ("zero","inverse")}, innovations_us={})
    values = {1:[], 2:[]}
    for path in files:
        try:
            run = replay(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError, OverflowError) as exc:
            result["excluded"][str(path)] = str(exc)
            continue
        for r in run.pop("observations"):
            values[r["quality"]].append(r["innovation"])
        result["files"][str(path)] = run
        result["states"][run["decision"]["state"]] += 1
        result["pairs"].update(run["decision"]["pairs"])
        result["gates"].update(run["gates"])
        for k, alternative in run["offline"].items():
            result["offline"][k][alternative["state"]] += 1
    for q, v in values.items():
        stats = dict(count=len(v))
        if v:
            stats.update(min=min(v), median=median(v), max=max(v), median_abs=median(map(abs,v)),
                         outside=sum(abs(x)>=2 for x in v),
                         below=sum(x<=-2 for x in v), above=sum(x>=2 for x in v))
        result["innovations_us"][q] = stats
    return result


if __name__ == "__main__":
    inputs = list(map(Path, sys.argv[1:])) or [Path(__file__).with_name("pair_trace_logs")]
    files = sorted({p for arg in inputs for p in (arg.glob("trace-*.txt") if arg.is_dir() else [arg])})
    summary = summarize(files)
    print(json.dumps(summary, indent=2))
    sys.exit(0 if summary["files"] and not summary["excluded"] else 1)
