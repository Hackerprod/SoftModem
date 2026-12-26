"""Informe offline por lote del protocolo de seguimiento MIB."""
import argparse
from pathlib import Path

from audit_track import counts, read, summary, table


def report_group(group):
    """Cuenta cada sesion una vez incluso cuando ambos brazos confirman."""
    rows = [r for _, _, trace, _ in group for r in trace]
    totals = counts(rows, "confirmed")
    closing = counts([trace[-1] for _, _, trace, _ in group], "confirmed")
    sessions = [counts(trace, "confirmed") for _, _, trace, _ in group]
    wins = sum(not raw and norm > 0 for _, _, raw, norm in sessions)
    losses = sum(raw > 0 and not norm for _, _, raw, norm in sessions)
    print("Sesion proyectada normalizada gana/empata/pierde",
          wins, len(group) - wins - losses, losses)
    print("Capturas ausentes", sum(not r["cap"] for r in rows),
          "picos elegibles", sum(r["cap"] and r["raw_stage"] >= 2 for r in rows),
          "SSS original/normalizada", counts(rows, "try")[:2])
    print("Saltos de trama por sesion",
          {i: [b["frame"] - a["frame"] for a, b in zip(trace, trace[1:])]
           for i, _, trace, _ in group})
    summary(group)
    # El cierre se compara en el ultimo intervalo programado, incluso sin captura.
    return bool(group) and wins > losses and totals[3] > totals[2] and closing[3] >= closing[2]


def report_batch(path):
    """Mantiene fuera del criterio primario las adquisiciones provisionales."""
    batch = list(read(path))
    strict = [s for s in batch if s[1] == "strict"]
    weak = [s for s in batch if s[1] == "weak"]
    print(path, "firmes", len(strict), "provisionales", len(weak),
          "sin seleccion", len(batch) - len(strict) - len(weak))
    print("|id|grupo|ajuste|rafagas|PSS|capturas|mediana salto|intentos|validos|confirmados|cierre 24|max sin confirmar|errores|")
    table(batch)
    print("Firmes")
    passed = report_group(strict)
    print("Criterio del lote", "PASS" if passed else "FAIL" if strict else "FAIL sin adquisicion firme")
    if weak:
        print("Provisionales")
        report_group(weak)
    return len(strict), passed


def main():
    """La replica condicional nunca sustituye los dos lotes primarios."""
    if not __debug__:
        raise RuntimeError("La auditoria requiere aserciones activas")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prefix", nargs="?", choices=("window", "track"), default="window")
    prefix = parser.parse_args().prefix
    print("Orden de cuatro columnas: directa original/normalizada, proyectada original/normalizada")
    primary = [report_batch(Path(f"{prefix}_{letter}.json")) for letter in "ab"]
    if sum(n for n, _ in primary) < 2:
        print("Replica condicional requerida")
        report_batch(Path(f"{prefix}_c.json"))
    print("Mejora repetida A y B", "PASS" if all(ok for _, ok in primary) else "FAIL")


if __name__ == "__main__":
    main()
