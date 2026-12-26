#!/usr/bin/env python3
"""Analiza los ensayos de retardo usando solo la biblioteca estandar."""
import argparse
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

PLAN_DEFAULT = Path(__file__).with_name("plan_original.json")
ENSAYOS_DEFAULT = Path(__file__).with_name("ensayos.json")


def cargar_json(path):
    """Lee JSON UTF-8 e incluye el archivo en los errores de lectura."""
    try:
        with path.open("r", encoding="utf-8-sig") as archivo:
            return json.load(archivo)
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"No se pudo leer {path}: {exc}") from exc


def numero(valor, contexto):
    """Convierte y valida un numero real finito."""
    if isinstance(valor, bool):
        raise ValueError(f"{contexto}: se esperaba un numero")
    try:
        resultado = float(valor)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{contexto}: se esperaba un numero, recibido {valor!r}") from exc
    if not math.isfinite(resultado):
        raise ValueError(f"{contexto}: el numero debe ser finito")
    return resultado


def extraer_ensayos(documento):
    """Obtiene ensayos de lista, tests o ensayos del archivo de captura."""
    ensayos = documento if isinstance(documento, list) else (
        documento.get("tests", documento.get("ensayos")) if isinstance(documento, dict) else None
    )
    if not isinstance(ensayos, list) or not all(isinstance(e, dict) for e in ensayos):
        raise ValueError("ensayos.json debe ser una lista o un objeto con lista 'ensayos'")
    return ensayos


def campos_salida(salida, indice):
    """Extrae delay_pairs y delay_vec de la linea MIB emitida por el equipo."""
    if not isinstance(salida, str):
        raise ValueError(f"ensayo {indice}: out debe ser texto")
    import re
    count = re.search(r"(?:^|\s)delay_pairs=(\d+)(?=\s|$)", salida)
    vector = re.search(r"(?:^|\s)delay_vec=(.*?)(?=\s+drift_ppm=|$)", salida)
    if not count or not vector:
        raise ValueError(f"ensayo {indice}: out debe incluir delay_pairs= y delay_vec=")
    return int(count.group(1)), vector.group(1).strip()


def parsear_vec(vector, esperado, contexto):
    """Valida la longitud y los campos A/B/edad_ms/deltaPSS de delay_vec."""
    if not isinstance(vector, str):
        raise ValueError(f"{contexto}: delay_vec debe ser texto")
    if esperado == 0:
        if vector.strip():
            raise ValueError(f"{contexto}: delay_vec debe estar vacio cuando delay_pairs=0")
        return []
    filas = [fila.strip() for fila in vector.split(",")]
    if len(filas) != esperado or any(not fila for fila in filas):
        raise ValueError(f"{contexto}: delay_vec tiene {len(filas)} elementos; delay_pairs={esperado}")
    pares = []
    for indice, fila in enumerate(filas, 1):
        campos = [campo.strip() for campo in fila.split("/")]
        if len(campos) != 4:
            raise ValueError(f"{contexto}, elemento {indice}: se esperaba A/B/edad_ms/deltaPSS")
        a = numero(campos[0], f"{contexto}, elemento {indice}, A")
        b = numero(campos[1], f"{contexto}, elemento {indice}, B")
        edad = numero(campos[2], f"{contexto}, elemento {indice}, edad_ms")
        if edad < 0:
            raise ValueError(f"{contexto}, elemento {indice}: edad_ms no puede ser negativa")
        pss = None if campos[3].lower() in ("", "x") else numero(campos[3], f"{contexto}, elemento {indice}, deltaPSS")
        diferencia = b - a
        if not any(math.isclose(diferencia, valido, abs_tol=1e-6) for valido in (134, 135)):
            raise ValueError(f"{contexto}, elemento {indice}: B-A={diferencia:g}; se esperaba 134 o 135")
        pares.append({"A": a, "B": b, "edad_ms": edad, "deltaPSS": pss})
    return pares


def resumen(pares):
    """Resume A/B, edades y acuerdo PSS contra CRS para una muestra."""
    if not pares:
        return {"n": 0}
    a, b = [p["A"] for p in pares], [p["B"] for p in pares]
    edades = [p["edad_ms"] for p in pares]
    pss = [p["deltaPSS"] for p in pares if p["deltaPSS"] is not None]
    error = [abs(p["deltaPSS"]) for p in pares if p["deltaPSS"] is not None]
    return {"n": len(pares), "A_mediana": statistics.median(a), "B_mediana": statistics.median(b),
            "A_mediana_abs": statistics.median(map(abs, a)), "B_mediana_abs": statistics.median(map(abs, b)),
            "edad_ms_mediana": statistics.median(edades), "edad_ms_max": max(edades),
            "PSS_n": len(pss), "PSS_mediana": statistics.median(pss) if pss else None,
            "PSS_vs_CRS_abs_mediana": statistics.median(error) if error else None,
            "PSS_vs_CRS_dentro_40": sum(x <= 40 for x in error)}


def analizar(plan, documento):
    """Calcula metricas por frecuencia, control y global, e informa completitud."""
    ensayos = extraer_ensayos(documento)
    observaciones, observado = [], []
    for i, ensayo in enumerate(ensayos, 1):
        comando_texto = ensayo.get("cmd", ensayo.get("command", ""))
        try:
            tokens = comando_texto.split() if isinstance(comando_texto, str) else []
            if tokens and tokens[0].lower() == "mib" and len(tokens) >= 3:
                f, c = int(tokens[1]), int(tokens[2])
            else:
                f = int(ensayo.get("freq", ensayo.get("frequency")))
                c = int(ensayo.get("command_id", ensayo.get("cmd_id")))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"ensayo {i}: cmd debe tener formato 'mib FRECUENCIA COMANDO'") from exc
        if "out" in ensayo:
            n, vector = campos_salida(ensayo["out"], i)
        else:
            n, vector = ensayo.get("delay_pairs"), ensayo.get("delay_vec", "")
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            raise ValueError(f"ensayo {i}: delay_pairs debe ser entero no negativo")
        observaciones.append({"clave": (f, c), "pares": parsear_vec(vector, n, f"ensayo {i}")})
        observado.append([f, c])
    orden = [[int(x[0]), int(x[1])] for x in plan.get("order", [])]
    controles_plan = [[int(x[0]), int(x[1])] for x in plan.get("controls", [])]
    controles_set = {tuple(x) for x in controles_plan}
    observado_experimental = [x for x in observado if tuple(x) not in controles_set]
    falta, extra = Counter(map(tuple, orden)) - Counter(map(tuple, observado_experimental)), Counter(map(tuple, observado_experimental)) - Counter(map(tuple, orden))
    controles_observados = [x for x in observado if tuple(x) in controles_set]
    observaciones_experimentales = [obs for obs in observaciones if obs["clave"] not in controles_set]
    controles_faltan = Counter(map(tuple, controles_plan)) - Counter(map(tuple, controles_observados))
    controles_extra = Counter(map(tuple, controles_observados)) - Counter(map(tuple, controles_plan))
    secuencia_esperada = orden + controles_plan
    orden_exacto = observado == secuencia_esperada
    todos_ensayos_completos = all(ensayo.get("complete") is True for ensayo in ensayos)
    complete = (orden_exacto and todos_ensayos_completos and not falta and not extra
                and not controles_faltan and not controles_extra)
    esperado = defaultdict(list)
    for f, c in orden:
        esperado[f].append(c)
    por_freq = {}
    for f, comandos in sorted(esperado.items()):
        muestras = [obs["pares"] for esperado_clave, obs in zip(orden, observaciones_experimentales)
                    if esperado_clave[0] == f and obs["clave"] == tuple(esperado_clave)]
        pares = [p for muestra in muestras for p in muestra]
        favor = sum(statistics.median(abs(p["B"]) for p in muestra) < statistics.median(abs(p["A"]) for p in muestra) for muestra in muestras if muestra)
        elegibles = len([muestra for muestra in muestras if muestra])
        r = resumen(pares)
        r.update({"comandos_esperados": len(comandos), "comandos_con_datos": elegibles,
                  "observaciones_B_mejor_que_A": favor,
                  "hipotesis_A_cerca_-134_4": bool(pares) and abs(r["A_mediana"] + 134.4) <= 40,
                  "hipotesis_B_cerca_0": bool(pares) and abs(r["B_mediana"]) <= 40,
                  "mayoria_observaciones_favorece_B": elegibles > 0 and favor > elegibles / 2})
        por_freq[str(f)] = r
    controles = {}
    for f, c in controles_plan:
        controles[f"{f}/{c}"] = resumen([p for obs in observaciones if obs["clave"] == (f, c) for p in obs["pares"]])
    globales = resumen([p for obs in observaciones if obs["clave"] not in controles_set for p in obs["pares"]])
    return {"completitud": {"complete": complete, "ensayos_observados": len(observado_experimental), "ensayos_plan": len(orden),
                            "orden_exacto": orden_exacto,
                            "faltan": [[f, c, n] for (f, c), n in sorted(falta.items())],
                            "extras": [[f, c, n] for (f, c), n in sorted(extra.items())],
                            "controles_faltan": [[f, c, n] for (f, c), n in sorted(controles_faltan.items())],
                            "controles_extras": [[f, c, n] for (f, c), n in sorted(controles_extra.items())]},
            "por_frecuencia": por_freq, "controles": controles, "global": globales}


def main():
    """Ejecuta el analisis y emite resultados JSON o un error legible."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ensayos", nargs="?", type=Path, default=ENSAYOS_DEFAULT)
    parser.add_argument("--plan", type=Path, default=PLAN_DEFAULT)
    args = parser.parse_args()
    try:
        resultado = analizar(cargar_json(args.plan), cargar_json(args.ensayos))
    except (ValueError, TypeError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(resultado, indent=2, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
