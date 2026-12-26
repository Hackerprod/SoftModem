"""Imprime las tablas de contraste desde el resultado guardado."""
import json
from pathlib import Path

data = json.loads(Path("resultados.json").read_text())
print("| Centro | gps01 | gps02 | gps03 |")
print("|---|---|---|---|")
for c in sorted(set(k.split("_")[0] for k in data["gps01"]["grupos"])):
    row = [c]
    for s in data.values():
        vals = []
        for r in ["alt", "direct"]:
            g = s["grupos"][c+"_"+r]
            a,b,d = g["medianas"]
            vals.append(f"{b:.2f}" + ("+"  if g["p_global"][1] <= .05 and b>max(a,d) else ""))
        row.append(" / ".join(vals))
    print("| " + " | ".join(row) + " |")
print()
print("| Serie y vuelta | -1200 | -1000 | -800 | +800 | +1000 | +1200 |")
print("|---|---|---|---|---|---|---|")
for name,s in data.items():
    for i,v in s["perfiles"].items():
        if v:
            print("| "+name+" "+i+" | "+" | ".join(f"{x:.3f}" for x in v.values())+" |")
