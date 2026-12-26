"""Banco pasivo de concentracion temporal del prefijo ciclico."""
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2] / "investigacion-gps-l1" / "relaciones"
N = 15360
LAG = 1024
TRIALS = 39
CP = {"normal": [80] + [72] * 6, "extendido": [256]}


def spectrum(x):
    """Recorta las frecuencias exteriores de una captura de un milisegundo."""
    if x.shape[-1] != 16000:
        raise ValueError("Longitud de captura incorrecta")
    f = np.fft.fft(x)
    return np.concatenate((f[..., :N//2], f[..., -N//2:]), axis=-1) * (N / 16000)


def windows(values, widths):
    """Pliega pares validos y suma los intervalos CP de cada fase por acumulacion."""
    period = sum(widths) + LAG * len(widths)
    folded = np.zeros((*values.shape[:-1], period), dtype=values.dtype)
    for start in range(0, values.shape[-1], period):
        part = values[..., start:start + period]
        folded[..., :part.shape[-1]] += part
    sums = np.cumsum(np.concatenate((np.zeros_like(folded[..., :1]), folded, folded), axis=-1), axis=-1)
    total = np.zeros_like(folded)
    offset = 0
    for width in widths:
        end = offset + width
        total += sums[..., end:end + period] - sums[..., offset:offset + period]
        offset = end + LAG
    return total


def search(x, lag=LAG):
    """Resta el fondo fuera del CP y pondera por el numero efectivo de pares."""
    a, b = x[:, :-lag], x[:, lag:]
    z = np.conj(a) * b
    count = z.shape[1]
    energy = (np.mean(abs(a)**2, axis=1) + np.mean(abs(b)**2, axis=1)) / 2
    if np.any(energy <= 0):
        raise ValueError("Captura sin energia")
    result = []
    for widths in CP.values():
        n = windows(np.ones(count), widths)
        inside = windows(z, widths)
        excess = inside - z.mean(axis=1, keepdims=True) * n
        scores = abs(excess) / (energy[:, None] * np.sqrt(n * (1 - n / count)))
        result.append(scores.max(axis=1))
    return np.stack(result, axis=1)


def evaluate(f, labels, rng):
    """Repite la seleccion completa en cada sustituto espectral."""
    groups = {key: np.flatnonzero(np.array(labels) == key) for key in sorted(set(labels))}
    groups = {k: v for k, v in groups.items() if len(v) >= 2}
    if not groups:
        return {"p": None, "pasa": False, "grupos": 0}

    def best(x):
        # La fase es independiente por archivo y el tipo de CP comun al grupo.
        peaks = search(x)
        medians = np.stack([np.median(peaks[idx], axis=0) for idx in groups.values()])
        i, j = np.unravel_index(medians.argmax(), medians.shape)
        return float(medians[i, j]), list(groups)[i], int(j), medians

    x = np.fft.ifft(f)
    score, key, j, table = best(x)
    controls = [float(np.median(search(x[groups[key]], lag)[:, j])) for lag in (992, 1056)]
    null = []
    for _ in range(TRIALS):
        phase = rng.uniform(-np.pi, np.pi, f.shape)
        null.append(best(np.fft.ifft(abs(f) * np.exp(1j * phase)))[0])
    p = (1 + sum(v >= score for v in null)) / (TRIALS + 1)
    # Comparacion descriptiva de cada grupo con los mismos maximos globales.
    details = {label: {mode: dict(pico=float(v), p_global=float(
        (1 + np.count_nonzero(np.array(null) >= v)) / (TRIALS + 1)))
        for mode, v in zip(CP, row)} for label, row in zip(groups, table)}
    return dict(detalle=details, grupos=len(groups), ganador=[key, list(CP)[j]], n=len(groups[key]),
                pico=score, controles=controls, p=p, pasa=p <= .05 and score > max(controls),
                maximos_nulos=null)


def read(folder):
    """Valida los archivos y excluye saturacion por muestra compleja."""
    files = sorted(folder.glob("*.iq"))
    if len(files) != 54:
        raise ValueError(folder)
    signals, labels, excluded = [], [], {}
    for file in files:
        _, center, route, rate = file.stem.split("_")
        raw = np.fromfile(file, dtype=np.int8)
        if rate != "16000000" or raw.size != 32000:
            raise ValueError(file)
        iq = raw.reshape(-1, 2)
        clipped = np.mean(np.any((iq == -128) | (iq == 127), axis=1))
        if clipped > .01:
            excluded[file.name] = float(clipped)
            continue
        signals.append(iq[:, 0] - 1j * iq[:, 1])
        labels.append(center + "_" + route)
    return spectrum(np.array(signals).reshape(-1, 16000)), labels, excluded


def synthetic(rng, mode):
    """Genera simbolos aleatorios con canal de dos caminos y deriva de frecuencia."""
    widths = CP.get(mode, [0])
    blocks = []
    for i in range(24):
        data = rng.normal(size=LAG) + 1j * rng.normal(size=LAG)
        symbol = np.fft.ifft(data, norm="ortho")
        blocks.append(np.r_[symbol[LAG-widths[i % len(widths)]:], symbol])
    wave = np.convolve(np.concatenate(blocks), np.r_[1., np.zeros(8), .35j])
    start = rng.integers(0, 7680)
    t = np.arange(N) / 15.36e6
    wave = wave[start:start+N] * np.exp(2j*np.pi*(3200*t + 2e5*t*t))
    wave += .35 * (rng.normal(size=N) + 1j*rng.normal(size=N))
    # Inserta ceros en altas frecuencias para pasar por la misma entrada de 16 MS/s.
    f = np.fft.fft(wave)
    return np.fft.ifft(np.r_[f[:N//2], np.zeros(16000-N), f[N//2:]]) * (16000 / N)


def main():
    """Separa semillas para que cada ensayo sea reproducible de forma independiente."""
    report = {}
    for i, mode in enumerate([*CP, "sin_cp"]):
        rng = np.random.default_rng(100+i)
        f = spectrum(np.stack([synthetic(rng, mode) for _ in range(3)]))
        result = evaluate(f, ["sintetico"]*3, rng)
        report[mode] = result
        if result["pasa"] != (mode in CP) or (mode in CP and result["ganador"][1] != mode):
            raise AssertionError(result)
    real = []
    for i, series in enumerate(["gps01", "gps02", "gps03"]):
        f, labels, excluded = read(ROOT / series)
        result = evaluate(f, labels, np.random.default_rng(200+i))
        result.update(validas=len(labels), excluidas=excluded)
        report[series] = result
        real.append(result)
    report["replica"] = all(r["pasa"] and r["ganador"] == real[0]["ganador"] for r in real)
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
