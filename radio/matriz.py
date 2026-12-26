"""Cruce documental sin acceso a radio ni puertos."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "investigacion-gps-l1" / "relaciones"
# Ejemplos interiores en MHz, DL y UL nominales. No son asignaciones locales.
BANDS = {"2/25": (1965, 1885), "30": (2355, 2310), "41 TDD": (2630, 2630),
         "4/66": (2135, 1735), "66": (2175, 1775), "5": (880, 835),
         "12": (737, 707), "13": (751, 782), "14": (763, 793),
         "17": (740, 710), "48 TDD": (3600, 3600), "71": (630, 676)}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def profiles(name):
    """Conserva el centro PLL, modo y tasa originales."""
    groups = read(name + "/perfil.json")["groups"]
    return {(g["center"], g["mode"], g["rate"]): g for g in groups}


def report():
    """Exige coherencia de ambas direcciones y compara solo grupos equivalentes."""
    meta = read("barrido01/meta.json")
    sweep = {}
    for p in meta["points"]:
        if p["phase"] == "sweep":
            sweep.setdefault(p["freq_mhz"], {})[p["direction"]] = p
    a, b = profiles("serie01"), profiles("serie02")
    if not meta["complete"] or a.keys() != b.keys():
        raise ValueError("Datos incompletos")
    print("# Comparacion documental LTE")
    print(f"\nBarrido de {min(sweep)} a {max(sweep)} MHz. Fuera indica ausencia del punto solicitado.")
    print("Las frecuencias son ejemplos nominales. TDD comparte frecuencia. WINDOW suma lecturas activas.")
    print("\n| Banda | Sentido | MHz | Modo | PLL solicitado MHz | WINDOW | Centro PLL de perfil mas cercano del mismo modo (MHz) | Delta PLL MHz |")
    print("|---|---|---:|---|---:|---:|---:|---:|")
    for band, pair in BANDS.items():
        for side, freq in zip(["TDD"] if pair[0] == pair[1] else ["DL", "UL"], pair):
            label = f"| B{band} | {side} | {freq} |"
            if freq not in sweep:
                print(label, "fuera | - | - | - | - |")
                continue
            points = sweep[freq]
            if set(points) != {"asc", "desc"}:
                raise ValueError(freq)
            (mode, pll), = {(p["mode"], p["pll_khz"]) for p in points.values()}
            flags = [r["window"] for p in points.values() for r in p["readings"]]
            center = min((c for c, m, _ in a if m == mode), key=lambda c: abs(c - pll))
            print(label, f"{mode} | {pll/1000:g} | {sum(flags)}/{len(flags)} | {center/1000:g} | {(pll-center)/1000:+g} |")
    print("\n## Pendientes exploratorias por grupo")
    print("\n| Centro PLL MHz | Modo | MS/s | Serie 01 pendiente | Score | Serie 02 pendiente | Score |")
    print("|---:|---|---:|---:|---:|---:|---:|")
    for key in sorted(a):
        c, m, r = key
        values = " | ".join(f"{g['slope']:+.2f} | {g['score']:.4f}" for g in (a[key], b[key]))
        print(f"| {c/1000:g} | {m} | {r/1e6:g} | {values} |")
    print("\nDelta = PLL solicitado menos centro. La proximidad no permite extrapolar pendientes.")
    print("Ni WINDOW ni los perfiles demuestran enganche, recepcion LTE, capacidad de TX o cobertura.")


if __name__ == "__main__":
    report()
