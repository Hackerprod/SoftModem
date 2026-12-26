"""Auditoria local de perfiles finales por reinicio sin acceso al receptor."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORDERS = {"a": "N"*9, "b": "N"*9, "wrap": "W"*3, "check": "NWWNWNNW", "pair": "N"*9}


def load_groups():
    """Validar el manifiesto completo y analizar los mismos bytes verificados."""
    files = {}
    for line in (ROOT / "DUAL_SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        if name in files or Path(name).name != name:
            raise ValueError("Entrada de manifiesto invalida")
        data = (ROOT / name).read_bytes()
        if sha256(data).hexdigest() != digest:
            raise ValueError("SHA256 incorrecto en " + name)
        files[name] = data
    groups = {}
    for group, order in ORDERS.items():
        doc = json.loads(files[f"dual_{group}.json"])
        rows = doc["sessions"]
        if doc["sha256"] != sha256(files["dual.bin"]).hexdigest():
            raise ValueError("Imagen incompatible")
        if len(rows) != len(order) or any(
            row["index"] != i or row.get("arm", arm) != arm
            for i, (row, arm) in enumerate(zip(rows, order), 1)
        ):
            raise ValueError("Secuencia de reinicios incompleta")
        groups[group] = rows
    print("SHA256 OK", len(files))
    return groups


def summarize(rows):
    """El contador MASK de dual.c suma las confirmaciones del brazo 1 bit 8."""
    counts = Counter()
    for row in rows:
        counts["reinicios"] += 1
        if row["status"] != "complete":
            counts["desconocidos"] += 1
            continue
        counts["completos"] += 1
        si = row["si"]
        n = row["mask"]["confirmed"]
        if row["trace"]:
            counts["con_traza"] += 1
            if n != sum(t["arm"] == 1 and bool(t["confirmed"] & 8) for t in row["trace"]):
                raise ValueError("Diferencia entre traza y MASK")
        # Los indicadores se sobrescriben y solo describen la ultima confirmacion.
        if n:
            counts["confirmados"] += 1
            counts["varias"] += n > 1
            flags = (si["support50"], si["support4"])
            counts[{(1,1): "ambos", (1,0): "solo50", (0,1): "solo4", (0,0): "ninguno"}[flags]] += 1
        else:
            counts["desconocidos"] += 1
        # SI exige ambos indicadores y otras condiciones de calidad y tiempo.
        counts["con_si"] += si["si_cap"] > 0
        counts["con_uper"] += row["full"]["status0"] > 0
        for key in ("si_pairs", "si_cap", "grants", "si_crc"):
            counts[key] += si[key]
        counts["uper"] += row["full"]["status0"]
    return [counts[key] for key in FIELDS]


FIELDS = "reinicios completos con_traza confirmados varias desconocidos ambos solo50 solo4 ninguno con_si con_uper si_pairs si_cap grants si_crc uper".split()


def main():
    """Mantener pair separado y comprobar duplicados exactos sin usar indices locales."""
    groups = load_groups()
    pair = groups.pop("pair")
    main_rows = sum(groups.values(), [])
    def signature(row):
        payload = {k: v for k, v in row.items() if k not in ("index", "seconds", "arm", "dual", "batch")}
        return json.dumps(payload, sort_keys=True)
    prior = {signature(row) for row in main_rows}
    print("Coincidencias exactas sin dual ni batch de pair con principales", sum(signature(row) in prior for row in pair))
    print("Grupo", *FIELDS)
    for group, rows in groups.items():
        print(group, *summarize(rows))
    for arm in "NW":
        print("check_" + arm, *summarize([r for r in groups["check"] if r["arm"] == arm]))
    print("Principales", *summarize(main_rows))
    print("pair", *summarize(pair))
    print("Sesgo de seleccion. SI requiere ambos indicadores. Los reinicios no identifican emisores independientes.")


if __name__ == "__main__":
    main()

