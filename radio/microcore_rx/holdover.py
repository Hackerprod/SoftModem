"""Compare live and frozen SF0 with strictly prior SF5 predictions on audited logs."""
import argparse
import json
from pathlib import Path
from statistics import median
import sys

from analyze_adapt import rows
from replay_recovery import Control, check, replay
from replay_pair_trace import extract
from replay_consensus import split_seed

FREEZE = 15
# The profile auditor checks identity, layout, CFO and the exact status.
# Keep every eligible point, including failures of the fit it helped form.
ELIGIBLE = {"pending", "fit", "range", "pair", "holdout", "delta"}


def observations(text, joint):
    """Rebuild the unrounded control at the freeze event and score future points."""
    trial = replay(text, 800, grid=True, joint=joint)
    check(len(trial["windows"]) == 12, "no complete tracking segment")
    plain, _, choice, innovations = extract(split_seed(text)[0])
    frozen = Control(trial["seed"])
    for ref in rows(plain, "REF"):
        sec = int(ref["sec"])
        if sec >= FREEZE:
            break
        if ref["status"] == "ok":
            batch = [o for o in innovations if o["sec"] == sec]
            check(frozen.update(sec, batch, choice["frame_cycles"]), "freeze update")
    window = next(w for w in rows(plain, "WINDOW") if int(w["sec"]) == FREEZE)
    check(abs(float(window["ppb"])-frozen.ppb) <= 0.050001
          and int(window["age"]) == FREEZE-frozen.last, "freeze boundary")

    points = []
    active, bias, ppm = False, 0.0, 0.0
    for r in rows(plain, "S5"):
        # The log describes the model AFTER this point, including on a reset.
        # Score with the preceding snapshot before advancing the history.
        age = float(r["age"])
        if age >= FREEZE and r["status"] in ELIGIBLE:
            phase = float(r["phase"])
            points.append(dict(age=age, elapsed=age-FREEZE, status=r["status"],
                               active=active, bias=bias, ppm=ppm,
                               live=abs(phase-float(r["base"])),
                               frozen=abs(phase-frozen.predict(age)),
                               prior=abs(phase-(bias+ppm*age)) if active else None))
        active, bias, ppm = bool(int(r["active"])), float(r["bias"]), float(r["ppm"])
    return dict(ppb=frozen.ppb, bias=frozen.bias, last_update=frozen.last, points=points)


def stats(values):
    """Absolute errors in microseconds with nearest-rank p95 and a strict gate."""
    data = sorted(values)
    n = len(data)
    below = sum(x < 2 for x in data)
    return dict(n=n, median_us=median(data) if n else None,
                p95_us=data[(95*n+99)//100-1] if n else None,
                below_2us=below, fraction_below_2us=below/n if n else None)


def compare(points):
    """Give the two controls both denominators for a matched three-way comparison."""
    active = [p for p in points if p["active"]]
    return dict(eligible=len(points), active=len(active),
                all_eligible={k:stats(p[k] for p in points) for k in ("live","frozen")},
                matched={k:stats(p[k] for p in active) for k in ("live","frozen","prior")})


def profile(root, name, details=False):
    """Pool observations within one physical profile, rejecting files atomically."""
    prefix = "recovery_"+name
    directory = root/(prefix+"_logs")
    files, excluded, points = {}, {}, []
    for path in sorted(directory.glob(prefix+"-*.txt")):
        try:
            run = observations(path.read_text(encoding="utf-8-sig"), name == "joint")
        except (ValueError, OSError, OverflowError, IndexError, KeyError) as error:
            excluded[path.name] = str(error)
            continue
        points.extend(run["points"])
        if not details:
            run["eligible"] = len(run.pop("points"))
        files[path.name] = run
    bins = {}
    for label, lo, hi in (("[0,10)",0,10), ("[10,20)",10,20), ("[20,inf)",20,float("inf"))):
        bins[label] = compare([p for p in points if lo <= p["elapsed"] < hi])
    bins["total"] = compare(points)
    return dict(included=len(files), files=files, excluded=excluded, bins=bins)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--details", action="store_true", help="Include prior snapshots and per-point errors")
    args = parser.parse_args()
    report = {name:profile(args.root,name,args.details) for name in ("grid","joint")}
    print(json.dumps(report,indent=2,allow_nan=False))
    sys.exit(0 if all(r["included"] and not r["excluded"] for r in report.values()) else 1)
