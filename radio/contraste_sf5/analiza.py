"""Reparte cada phasevec en SF0 (A, C) y SF5 (B, D). Uso: analiza.py archivo..."""
import collections, json, re, statistics, sys
ORDER = "ABDC" "BCAD" "CDBA" "DACB"
for path in sys.argv[1:]:
    raw = open(path, encoding="utf-8").read()
    rows = [json.loads(x) for x in raw.splitlines()] if path.endswith("jsonl") else json.loads(raw)["tests"]
    table = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        khz = r.get("khz") or int(r["cmd"].split()[1])
        m = re.search(r"phasevec=(\S+) ", r["out"])
        if not m: continue
        for phase, item in zip(ORDER, m[1].split(",")):
            status, _, peak, _, _ = map(int, item.split("/"))
            if status < 5: table[khz][phase].append((status, peak))
    print(path[-60:])
    for khz, t in sorted(table.items()):
        print("  %d kHz " % khz + "  ".join("%s %d/%d pico %.2f" % (p, sum(s == 0 for s, _ in t[p]), len(t[p]), statistics.median(k for _, k in t[p]) / 1000) for p in "ACBD" if t[p]))
