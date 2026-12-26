#!/usr/bin/env python3
"""Summarize RX trial JSON records and their MIB verification state."""

import json
import re
import sys
from pathlib import Path


MIB_RE = re.compile(r"^MIB\s+(.+)$", re.MULTILINE)


def fields(line):
    """Parse whitespace-separated key=value MIB counters."""
    result = {}
    for token in line.split():
        if "=" in token:
            key, value = token.split("=", 1)
            result[key] = value
    return result


def triple(value):
    """Return exactly three integer counters, or None for invalid input."""
    try:
        values = [int(part) for part in value.split("/")]
        return values if len(values) == 3 else None
    except (ValueError, AttributeError):
        return None


def integer(data, key):
    """Parse a required integer field without accepting missing values."""
    try:
        return int(data[key])
    except (KeyError, ValueError, TypeError):
        return None


def analyze(trial):
    """Extract fast/norm and MIB evidence from a single execution."""
    match = MIB_RE.search(trial.get("out", ""))
    data = fields(match.group(1)) if match else {}
    fixed, coherent, negative = (triple(data.get(k)) for k in
                                 ("branch_fixed", "coherent", "negative"))
    nprb, ports = (triple(data.get(k)) for k in ("mib_nprb", "mib_ports"))
    verified = (integer(data, "errors") == 0 and integer(trial, "exit") == 0
                and fixed is not None and fixed[1] >= 2 and fixed[2] == 1
                and coherent is not None and coherent[0] >= 1
                and negative == [0, 0, 0]
                and nprb is not None and nprb[0] in (6, 15, 25, 50, 75, 100)
                and ports is not None and ports[0] in (1, 2, 4)
                and integer(data, "age_first_ms") is not None
                and integer(data, "age_first_ms") >= 0)
    return data, verified


def main(path):
    """Print compact counters per execution and aggregate hit/probe totals."""
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    tests = document.get("tests", [])
    totals = {"fast": {"probes": 0, "hits": 0, "runs": 0, "mib": 0,
                       "bursts": 0, "sss": 0, "norm_matches": 0},
              "norm": {"probes": 0, "hits": 0, "runs": 0, "mib": 0,
                       "bursts": 0, "sss": 0, "norm_matches": 0}}
    print("run mode bursts sss matches norm_matches age_first_ms mib_verified probes40 hits40 errors")
    for index, trial in enumerate(tests, 1):
        data, verified = analyze(trial)
        mode = "norm" if re.search(r"\bnorm\b", trial.get("cmd", "")) else "fast"
        total = totals[mode]
        total["probes"] += integer(data, "probes40") or 0
        total["hits"] += integer(data, "hits40") or 0
        total["runs"] += int((integer(data, "matches") or 0) > 0)
        total["mib"] += int(verified)
        total["bursts"] += integer(data, "bursts") or 0
        total["sss"] += integer(data, "sss") or 0
        total["norm_matches"] += integer(data, "norm_matches") or 0
        print(index, mode, data.get("bursts", "-"), data.get("sss", "-"), data.get("matches", "-"),
              data.get("norm_matches", "-"), data.get("age_first_ms", "-"), int(verified),
              data.get("probes40", "-"), data.get("hits40", "-"),
              data.get("errors", "-"))
    for mode, total in totals.items():
        print(f"{mode}: bursts={total['bursts']} sss={total['sss']} norm_matches={total['norm_matches']} "
              f"runs_with_matches={total['runs']} runs_with_mib={total['mib']} "
              f"probes40={total['probes']} hits40={total['hits']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "trials.json")
