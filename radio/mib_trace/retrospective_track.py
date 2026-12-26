"""Offline gate eligibility and timing replay. Never infer decoder outcomes."""
from statistics import median

from audit_chip import NA
from audit_sss import outcome, sessions
from replay_chip import nearest

FILES = ("sss_a.json", "sss_b.json", "cross_a.json")
PEAK = 1 << 7


def predictions(rows, gate):
    """Replay a separate causal timeline per reset and gate as in replay_chip."""
    last = None
    periods = []
    for row in rows:
        pred = NA
        if row["cap"] and periods:
            frame, origin = last
            cycles = (row["frame"] - frame) * median(periods) - (row["elapsed"] - origin)
            pred = nearest(cycles * .064)
        if gate == "a":
            assert pred == row["predicted"]
        yield pred

        # Update only after predicting this slot. Both gates see the same peak.
        if outcome(row, gate) != "accept":
            continue
        start = row["peak_start"]
        assert row["cap"] and 0 <= start <= 640
        raw = nearest(((start / .064 + 104000) / 15 - 15) / 8) * 8 + 15
        assert nearest((raw * 15 - 104000) * .064) == start
        boundary = row["elapsed"] + 15 * raw - 104000
        if last:
            frame, origin = last
            assert boundary > origin and row["frame"] > frame
            periods.append((boundary - origin) / (row["frame"] - frame))
        last = row["frame"], boundary


def summarize(data):
    """Count real peak decoder results separately from projected timing coverage."""
    valid = [r for r, a, n in data if r["valid"] & PEAK]
    eligible = [sum(outcome(r, g) == "accept" for r in valid) for g in "an"]
    gain = sum(outcome(r, "a") != "accept" and outcome(r, "n") == "accept" for r in valid)
    loss = sum(outcome(r, "a") == "accept" and outcome(r, "n") != "accept" for r in valid)
    assert eligible[1] - eligible[0] == gain - loss
    common = [(a - r["peak_start"], n - r["peak_start"]) for r, a, n in data
              if r["try"] & PEAK and 0 <= a <= 640 and 0 <= n <= 640]
    timing = ["-"] * 5
    if common:
        timing = [median(col) for col in zip(*common)]
        timing += [median(map(abs, col)) for col in zip(*common)]
        timing.append(median(abs(n) - abs(a) for a, n in common))
    return (len(data), sum(r["cap"] for r, a, n in data),
            sum(bool(r["try"] & PEAK) for r, a, n in data), len(valid),
            *eligible, gain, loss, sum(0 <= a <= 640 for r, a, n in data),
            sum(0 <= n <= 640 for r, a, n in data), len(common), *timing)


def main():
    """Keep all resets and pool slots by acquisition class only after replay."""
    if not __debug__:
        raise RuntimeError("Assertions required")
    print("source reset group slots cap peak7 valid7 eligibleA eligibleN gain loss "
          "inRangeA inRangeN commonPeak medA medN medAbsA medAbsN medPairedAbsNminusA")
    groups = {}
    for file, i, group, rows, _ in sessions(FILES):
        data = list(zip(rows, list(predictions(rows, "a")), list(predictions(rows, "n")), strict=True))
        print(file, i, group, *summarize(data))
        groups.setdefault(group, []).append(data)
    for group, resets in groups.items():
        print("pooled", len(resets), group, *summarize([x for reset in resets for x in reset]))


if __name__ == "__main__":
    main()
