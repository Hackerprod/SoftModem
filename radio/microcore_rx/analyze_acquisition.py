"""Audit one complete six-round joint segment per file, including missed acquisitions."""
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys

from analyze_adapt import strict
from analyze_joint import NAMES

ACQ = "attempts capture pss_low none layout sf5 veto sf0"
WIN = "none empty metric margin pss cfo layout sf5"
WEAK = "mismatch weak_pss cfo metric margin"
FLOAT_FIELDS = {
    "ANCHOR": {"delta_hz", "residual_us"},
    "PAIR": {"cfo"},
    "PROBE": {"metric", "second"},
    "CFO": {"hz", "post"},
    "REF": {"age", "phase", "predicted", "error", "before", "after"},
    "WINDOW": {"ppb"},
    "FILTER": {"init", "slow", "fast", "phase", "filtered"},
    "BUF": {"rho2", "hz"},
}
PROBES = ("attempts accounted capture pss_low identity " + WEAK +
          " no_prior waiting innovation disagreement ok outlier budget")


def check(condition, message):
    """Keep integrity checks active under optimized Python."""
    if not condition:
        raise ValueError(message)


class Trace:
    """Consume complete records in wire order without repairing serial damage."""
    def __init__(self, text):
        check("\0" not in text and not re.search(r"\b(LATE|DROP)\b", text), "damaged, LATE or DROP")
        self.lines = iter(line.strip() for line in text.splitlines() if line.strip())
        self.line = next(self.lines, "")
        # A cold start can prepend ESP initialization messages before PAIR.
        while re.fullmatch(r"[EI] \(\d+\) (esp_timer|phy_init|esp_sdr): .+", self.line):
            self.line = next(self.lines, "")

    def take(self, tag, fields, sec=None, strings=()):
        parts = self.line.split()
        names = (["sec"] if sec is not None else []) + fields.split()
        check(parts[:1] == [tag] and len(parts) == len(names)+1, f"expected {tag}, got {self.line}")
        row = {}
        for name, token in zip(names, parts[1:]):
            key, sep, value = token.partition("=")
            check(key == name and sep and value, f"invalid {tag}.{name}")
            if name in strings:
                row[name] = value
            elif name in FLOAT_FIELDS.get(tag, ()):
                row[name] = float(value)
                check(math.isfinite(row[name]), f"invalid {tag}.{name}")
            else:
                row[name] = int(value)
        check(sec is None or row["sec"] == sec, f"{tag} sec={sec}")
        self.line = next(self.lines, "")
        return row


def reference(trace, sec, events):
    """Infer only visible probe outcomes. A low PSS emits no PROBE record."""
    quality = {}
    while trace.line.startswith("PROBE "):
        r = trace.take("PROBE", "try quality same sf metric second", sec)
        i, q = r["try"], r["quality"]
        check(i in (0, 1) and i > max(quality, default=-1) and q in (-1, 0, 1, 2), "probe order")
        check(quality.get(0) not in (-1, 2), "retry after terminal probe")
        quality[i] = q
        events[q] += 1
    update = trace.line.startswith("CFO ")
    kept = 0
    if update:
        r = trace.take("CFO", "hz post kept", sec)
        kept = r["kept"]
        check(kept in (0, 1) and (not kept or abs(r["hz"]) <= 7500), "CFO")
    detail = " status=ok " in trace.line or " status=outlier " in trace.line
    fields = "status" + (" quality age phase predicted error before after" if detail else "")
    r = trace.take("REF", fields, sec, ("status",))
    status = r["status"]
    events[status] += 1
    check(update == (status == "ok"), "CFO/REF")
    last = max(quality, default=-1)
    if detail:
        check(quality.get(last) == r["quality"] in (1, 2), "REF quality")
        if r["quality"] == 1:
            check(quality == {0: 1, 1: 1} and abs(r["error"]) <= 2, "weak confirmation")
            events["weak"] += 1
    elif status == "identity":
        check(quality.get(last) == -1, "identity veto")
    else:
        check(status in ("unconfirmed", "capture") and quality.get(last) not in (-1, 2), "REF status")
        check(status != "capture" or last < 1, "capture after retry")
    # An unconfirmed or failed capture can hide a first attempt with low PSS.
    events["retry"] += last == 1 or status == "unconfirmed" or (status == "capture" and last == 0)
    events["ambiguous"] += status == "capture" and last == -1
    events["first_weak"] += quality.get(0) == 1
    events["second_visible"] += last == 1
    return kept, update


def window(trace, sec, kept, last, arms):
    """Verify common buffers, rotation, skips and strict confirmations."""
    check(trace.take("WINDOW", "ppb age", sec)["age"] == sec-last, "window age")
    state = trace.take("FILTER", "count init slow fast phase filtered", sec)
    check(state["count"] == kept, "filter history")
    frame = sec*100-1
    flags = []
    for j in range(4):
        b = trace.take("BUF", "frame order valid cp used rho2 hz", sec, ("valid", "cp"))
        check(frame < b["frame"] < (sec+1)*100, "frame order")
        frame = b["frame"]
        check(b["order"] == (j+4*(sec//5-1)) % len(NAMES), "rotation")
        cp = list(map(int, b["cp"].split("/")))
        check(len(cp) == 7 and len({cp[i] for i in (0,1,2,3,5)}) == 1, "CP")
        check(re.fullmatch("[01x]{6}[01x-]", b["valid"]), "buffer flags")
        check(b["used"] == int(b["valid"][6] != "-") and cp[6] == (cp[0] if b["used"] else -1), "prefix")
        flags.append(b["valid"])
    confirmed = False
    for i, name in enumerate(NAMES):
        a = trace.take("ARM", "id dec reject cp crc valid coherent inter neg confirmed rb ports errors", sec)
        bits = [f[i] for f in flags]
        check(a["id"] == i and a["neg"] == a["errors"] == 0, f"ARM {name}")
        check(bits.count("1") == a["valid"] and bits.count("x") == a["reject"], "ARM flags")
        check(a["dec"]+a["reject"]+bits.count("-") == 4 and a["valid"] <= a["crc"] <= a["dec"], "ARM counts")
        arms[name].update(windows=1, valid=a["valid"], strict=int(strict(a)))
        # Frame order above guarantees distinct physical frames within this window.
        if i == 0:
            confirmed = strict(a) and a["crc"] == a["valid"] and bits.count("1") >= 2
    return confirmed


def counts(trace, tag, fields):
    """Counter rows must consist only of nonnegative integers."""
    row = trace.take(tag, fields)
    check(all(type(n) is int and n >= 0 for n in row.values()), tag)
    return row


def audit(text):
    """Check the exact phase prefix and reconcile physical attempts with outcomes."""
    trace = Trace(text)
    anchor = None
    if trace.line.startswith("ANCHOR "):
        anchor = trace.take("ANCHOR", "hypothesis pci delta_hz residual_us", strings=("hypothesis",))
        check(anchor["hypothesis"] == "sf5_pair" and 0 <= anchor["pci"] <= 503, "anchor identity")
        check(abs(anchor["delta_hz"]) < 7000 and abs(anchor["residual_us"]) < 2, "anchor bounds")
    start = trace.take("PAIR", "acquired bursts pss cfo ppb")
    hit = start["acquired"]
    check(hit in (0, 1), "acquired")
    direct = int(hit and anchor is None)
    confirmed_windows = []
    events = Counter()
    arms = {name: Counter(windows=0, valid=0, strict=0) for name in NAMES}
    kept = last = 0
    if hit:
        for sec in range(1, 61):
            if sec % 5 in (1, 3):
                delta, ok = reference(trace, sec, events)
                kept += delta
                if ok:
                    last = sec
            elif sec % 5 == 0:
                if window(trace, sec, kept, last, arms):
                    confirmed_windows.append(sec)

    acq, win = Counter(), Counter(dict.fromkeys(WIN.split(), 0))
    bins = {}
    for phase in range(12):
        for parity in range(2):
            key = (phase, parity)
            row = counts(trace, "ACQ", "phase parity " + ACQ)
            check((row.pop("phase"), row.pop("parity")) == key, "ACQ order")
            check(sum(row.values()) == 2*row["attempts"], "ACQ outcomes")
            bins[key] = row
            acq.update(row)
            if row["none"]:
                w = counts(trace, "WIN", "phase parity " + WIN)
                check((w.pop("phase"), w.pop("parity")) == key, "WIN order")
                check(w["none"] == row["none"] >= w["empty"], "WIN denominator")
                check(all(w[k] <= w["none"]-w["empty"] for k in WIN.split()[2:]), "WIN flags")
                win.update(w)
    total = counts(trace, "ACQ_TOTAL", "attempts accounted")
    n = acq["attempts"]
    check(total["attempts"] == total["accounted"] == n and 1 <= n <= 72, "ACQ_TOTAL")
    check(acq["sf0"] == direct and (direct or n == 72), "six rounds")
    if anchor is not None:
        check(hit and not acq["capture"] and acq["sf5"] >= 2, "missing SF5 pair")
        check(abs(start["cfo"]) <= 50000 and abs(start["ppb"]) <= 30000, "anchor seed")
    check(n-acq["capture"] == start["bursts"] == start["pss"]+acq["pss_low"], "PAIR counts")
    order = [(i % 12, (i//12) % 2) for i in range(n)]
    check(all(r["attempts"] == order.count(k) for k, r in bins.items()), "phase sequence")
    check(bins[order[-1]]["sf0"] == direct, "terminal SF0")

    p = counts(trace, "PROBE_TOTAL", PROBES)
    check(p["attempts"] == p["accounted"] == sum(p[k] for k in PROBES.split()[2:-1]), "probe outcomes")
    retries = p["attempts"] + p["budget"] - hit*24
    check(events["retry"] <= retries <= events["retry"]+events["ambiguous"], "probe budget")
    check(events["second_visible"] <= retries-p["budget"] and p["budget"] <= events["unconfirmed"], "retry budget")
    check(all(p[k] == events[k] for k in ("capture","identity","ok","outlier")), "REF totals")
    check(events[0] == sum(p[k] for k in WEAK.split()), "weak gate")
    check(events[2]+events["weak"] == p["ok"]+p["outlier"], "strong gate")
    check(events[1] == events["weak"]+sum(p[k] for k in ("waiting","no_prior","innovation","disagreement")), "weak outcomes")
    check(events["weak"]+p["disagreement"] <= p["waiting"] <= events["first_weak"], "weak prior")
    end = trace.take("END", "errors stack")
    check(end["errors"] == 0 and end["stack"] > 0, "END")
    check(trace.take("lte_joint", "segment result") == dict(segment=1, result=0), "segment")
    check(trace.line == "CODIGO 0" and not list(trace.lines), "incomplete or extra run")
    # PAIR acquired indicates tracking started. Only a clean fixed arm can
    # promote a fallback hypothesis to a confirmed acquisition.
    source = "hypothesis" if anchor else "direct" if direct else "failed"
    return dict(ACQ=acq, WIN=win, PROBE_TOTAL=p, arms=arms, source=source,
                anchor=anchor, confirmed_windows=confirmed_windows,
                acquired=int(direct or bool(confirmed_windows)))


def summarize(files):
    """Reject whole files atomically so partial runs never contribute data."""
    result = dict(included=0, acquired=0, excluded={}, ACQ=Counter(), WIN=Counter(),
                  sources=Counter(direct=0, hypothesis=0, failed=0),
                  confirmed_hypotheses=0, hypotheses={},
                  PROBE_TOTAL=Counter(), arms={name: Counter() for name in NAMES})
    for path in files:
        try:
            trial = audit(path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as error:
            result["excluded"][str(path)] = str(error)
            continue
        result["included"] += 1
        result["acquired"] += trial["acquired"]
        result["sources"][trial["source"]] += 1
        if trial["anchor"]:
            result["confirmed_hypotheses"] += trial["acquired"]
            result["hypotheses"][str(path)] = dict(**trial["anchor"],
                                                   confirmed_windows=trial["confirmed_windows"])
        for key in ("ACQ", "WIN", "PROBE_TOTAL"):
            result[key].update(trial[key])
        for name in NAMES:
            result["arms"][name].update(trial["arms"][name])
    return result


if __name__ == "__main__":
    inputs = list(map(Path, sys.argv[1:])) or [Path(__file__).with_name("acquisition_logs")]
    files = sorted({p for arg in inputs for pattern in ("acq-*.txt", "anchor-*.txt")
                    for p in (arg.glob(pattern) if arg.is_dir() else [arg])})
    summary = summarize(files)
    print(json.dumps(summary, indent=2))
    sys.exit(0 if summary["included"] else 1)
