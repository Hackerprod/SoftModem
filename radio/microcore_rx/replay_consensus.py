"""Audit seeded consensus independently of fixed-arm PBCH confirmation."""
from collections import Counter
import json
from pathlib import Path
import re
from statistics import median
import sys

from analyze_acquisition import check
from analyze_adapt import rows, strict
from replay_pair_trace import choose, extract, llround, replay as replay_trace


def estimate(candidates, frame, us):
    """Reserve the last two captures before forming the training slopes."""
    size = len(candidates)
    if size < 5:
        return dict(status="too_few")
    train = candidates[:-2]
    slopes = []
    for j, later in enumerate(train):
        for earlier in train[:j]:
            delta = later["boundary"] - earlier["boundary"]
            if delta <= 0:
                return dict(status="order")
            n = llround(delta/frame)
            if not n:
                return dict(status="same_frame")
            nominal = n*float(frame)
            slopes.append(1e9*(float(delta)-nominal)/nominal)
    center = median(slopes)
    fitted = -llround(-center) if center < 0 else llround(center)
    result = dict(ppb=fitted, slopes=len(slopes), status="range")
    if abs(fitted) > 30000:
        return result
    # A valid subset would suffice for the original rule. Here every edge
    # must pass, including both reserved observations and every cross pair.
    pairs = choose(candidates, fitted, us, frame)["pairs"]
    result["pairs"] = pairs
    result["status"] = "unanimous" if pairs["match"] == size*(size-1)//2 else "conflict"
    return result


def split_seed(text):
    """Accept exactly one SEED record directly before the traced choice."""
    lines = text.splitlines()
    positions = [i for i, line in enumerate(lines) if line.startswith("SEED ")]
    check(len(positions) == 1, "SEED count")
    pos = positions[0]
    check(pos+1 < len(lines) and lines[pos+1].startswith("CHOICE "), "SEED position")
    m = re.fullmatch(r"SEED original=(-?\d+) effective=(-?\d+) state=(rescued|unchanged) prior=(\w+)",
                     lines.pop(pos))
    check(m, "SEED format")
    original, effective, state, prior = m.groups()
    return "\n".join(lines), int(original), int(effective), state, prior


def replay(text):
    """Validate effective tracking, original decision and rescue eligibility."""
    trace, original, effective, state, prior = split_seed(text)
    run = replay_trace(trace)
    plain, candidates, choice, observations = extract(trace)
    check(abs(original) <= 30000 and effective == choice["ppb"], "SEED values")
    frame, us = choice["frame_cycles"], choice["us"]
    decision = run["decision"]["state"]
    base = decision
    fit = dict(status="not_needed")
    if decision not in ("direct", "incomplete"):
        base = choose(candidates, original, us, frame)["state"]
        if base != "chosen":
            fit = estimate(candidates, frame, us)
    check(prior == base, "original decision")
    rescued = fit["status"] == "unanimous"
    check(state == ("rescued" if rescued else "unchanged"), "rescue state")
    check(effective == (fit["ppb"] if rescued else original), "effective seed")
    check(decision == ("chosen" if rescued else base), "final decision")

    # Until the first accepted clock update the initialized predictor is linear.
    first_ok = next((int(r["sec"]) for r in rows(plain,"REF") if r["status"] == "ok"), 61)
    for obs in observations:
        if obs["sec"] <= first_ok:
            predicted = obs["dt"]/(100*frame)*effective/1000.0
            check(abs(predicted-obs["prediction"]) < 1e-9, "initial prediction")
    for w in rows(plain, "WINDOW"):
        if int(w["sec"]) < first_ok:
            check(float(w["ppb"]) == effective, "initial window seed")

    # replay_trace already checks unique physical frames and valid BUF counts.
    fixed = [r for r in rows(plain, "ARM") if int(r["id"]) == 0]
    strict_windows = [int(r["sec"]) for r in fixed if strict(r)]
    clean = [int(r["sec"]) for r in fixed if strict(r) and int(r["crc"]) == int(r["valid"])]
    check(clean == run["confirmed_windows"], "fixed PBCH windows")
    return dict(original=original, effective=effective, prior=prior, state=state,
                decision=decision, fit=fit, count=len(candidates), gates=run["gates"],
                pbch=dict(windows=len(fixed), strict=strict_windows, clean=clean))


def summarize(files):
    """Partition outcomes before counting PBCH evidence. Exclude partial runs."""
    result = dict(files={}, excluded={}, prior=Counter(), fits=Counter(), groups={})
    for path in files:
        try:
            run = replay(path.read_text(encoding="utf-8-sig"))
        except (ValueError, OSError, OverflowError) as exc:
            result["excluded"][str(path)] = str(exc)
            continue
        result["files"][str(path)] = run
        result["prior"][run["prior"]] += 1
        result["fits"][run["fit"]["status"]] += 1
        group = "rescued" if run["state"] == "rescued" else run["decision"]
        counts = result["groups"].setdefault(group, Counter())
        pbch = run["pbch"]
        counts.update(runs=1, windows=pbch["windows"], strict=len(pbch["strict"]),
                      clean=len(pbch["clean"]), confirmed_runs=int(bool(pbch["clean"])))
    return result


if __name__ == "__main__":
    inputs = list(map(Path, sys.argv[1:])) or [Path(__file__).with_name("consensus_logs")]
    files = sorted({p for arg in inputs for p in (arg.glob("consensus-*.txt") if arg.is_dir() else [arg])})
    summary = summarize(files)
    print(json.dumps(summary, indent=2))
    sys.exit(0 if summary["files"] and not summary["excluded"] else 1)
