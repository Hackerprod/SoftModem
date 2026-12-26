"""Compara el detector LTE con cinco correcciones CFO sobre muestras sinteticas."""
from collections import Counter
from pathlib import Path

import numpy as np

if __package__:
    from . import lte_sync as lte
    from .sensibilidad import CHANNELS, RATE
else:
    import lte_sync as lte
    from sensibilidad import CHANNELS, RATE


SEED = 871309
BANK = (0, -3750, 3750, -7500, 7500)
OFFSETS = range(-7500, 7501, 1875)
REPEATS = 8


def joint(x, result):
    """Recupera el producto de las dos correlaciones del ganador de detect."""
    pci, duplex, half, t = result
    group, root = divmod(pci, 3)
    p = x[t:t + lte.N]
    start = t - lte.DISTANCE[duplex]
    y = np.fft.fft(x[start:start + lte.N])[lte.BINS]
    a = abs(np.vdot(lte.symbol(lte.pss(root)), p)) / np.sqrt(lte.N * np.vdot(p, p).real)
    b = abs(lte.bank(root)[168 * half + group] @ y) / (np.linalg.norm(y) * np.sqrt(y.size))
    return a * b


def compare(x):
    """Devuelve el original y el maximo global de los ganadores ya filtrados."""
    base = lte.detect(x)
    winner = base
    best = joint(x, base) if base is not None else 0
    time = np.arange(x.size) / RATE
    for hz in BANK[1:]:
        corrected = x * np.exp(-2j * np.pi * hz * time)
        result = lte.detect(corrected)
        if result is not None:
            score = joint(corrected, result)
            if score > best:
                winner, best = result, score
    return base, winner


def trial(rng, channel, hz, snr, duplex, half, kind):
    """Genera una captura nueva por control con canal de dos trayectos y AWGN."""
    delay = int(rng.integers(1, 501))
    pci = int(rng.integers(504))
    t = delay + lte.DISTANCE[duplex] + 9
    real, imag = rng.standard_normal((2, t + lte.N + 64))
    noise = (real + 1j * imag) * np.sqrt(10 ** (-snr / 10) / 2)
    if kind == "ruido":
        return noise, None
    wave = np.pad(lte.fixture(pci, duplex, half, delay), (0, 64))
    expected = (pci, duplex, half, t)
    if kind == "pss":
        wave[:t - 9] = 0
        expected = None
    low, high, gain = CHANNELS[channel]
    lag = int(rng.integers(low, high + 1))
    if lag:
        wave[lag:] += gain * np.exp(2j * np.pi * rng.random()) * wave[:-lag].copy()
    carrier = np.exp(2j * np.pi * (rng.random() + hz * np.arange(wave.size) / RATE))
    return wave * carrier + noise, expected


def measure(streams, channel, hz, snr):
    """Cuenta una sola decision por captura y metodo, incluso con varios picos."""
    counts = Counter()
    for _ in range(REPEATS):
        for duplex in lte.DISTANCE:
            for half in (0, 1):
                for kind, rng in streams.items():
                    x, expected = trial(rng, channel, hz, snr, duplex, half, kind)
                    results = compare(x)
                    for method, found in enumerate(results):
                        if expected is None:
                            counts[kind, method] += int(found is not None)
                        elif found is None:
                            counts["omitido", method] += 1
                        elif found == expected:
                            counts["exacto", method] += 1
                        elif found[:3] == expected[:3]:
                            counts["tiempo", method] += 1
                        else:
                            counts["identidad", method] += 1
                    if expected is not None:
                        counts["perdidos"] += int(results[0] == expected != results[1])
    return counts


def report():
    """Resume los resultados pareados y el limite de falsas alarmas por clase."""
    streams = dict(zip(("par", "ruido", "pss"), map(np.random.default_rng,
                       np.random.SeedSequence(SEED).spawn(3))))
    total = Counter()
    rows = []
    n = REPEATS * len(lte.DISTANCE) * 2
    for snr in (6, 0):
        for channel in CHANNELS:
            for hz in OFFSETS:
                counts = measure(streams, channel, hz, snr)
                total.update(counts)
                values = [f"{counts[key, 0]}/{counts[key, 1]}" for key in
                          ("exacto", "omitido", "tiempo", "identidad", "ruido", "pss")]
                rows.append(f"| {channel} | {snr} | {hz} | " + " | ".join(values) + " |")
    size = n * len(rows)
    summary = []
    for key in ("exacto", "omitido", "tiempo", "identidad", "ruido", "pss"):
        summary.append(f"| {key} | {total[key, 0]} | {total[key, 1]} |")
    intro = f"""# Compensacion sintetica de frecuencia LTE

Ejecutar python -B cfo.py en radio para regenerar este archivo. NumPy {np.__version__},
semilla {SEED}. Cada fila usa {n} pares, {n} controles de ruido y {n} de PSS sola.
Tres flujos independientes sin reinicio entre filas. Ambos metodos reciben la misma
captura. FDD y TDD, ambas mitades equilibradas. PCI y retardo aleatorios.
Canales de sensibilidad.py con eco de fase uniforme. SNR referida al trayecto
directo. Se prueban las frecuencias del banco y sus puntos medios.

Banco en Hz por orden de desempate {BANK}. Se aplica detect sin cambios
a cada correccion. Se conserva el mayor producto normalizado PSS por SSS
entre los resultados aceptados con ambos umbrales originales de 0.65.
Una alarma por captura como maximo. Exacto exige PCI, duplex, mitad e inicio
util directo. Tiempo indica solo error de muestra. Identidad incluye duplex y mitad.

## Totales por metodo sobre {size} capturas por clase

| Resultado | Original | Banco |
|---|---:|---:|
""" + "\n".join(summary)
    intro += f"""

El banco pierde {total['perdidos']} aciertos originales. Ruido y pss cuentan falsas
alarmas. Con cero falsas alarmas en {size} ensayos independientes el limite superior
unilateral del 95% para la tasa media de esa clase es {1 - 0.05 ** (1 / size):.3%}.
No garantiza ese limite por fila ni en radio real.

## Desglose original/banco

| Canal | SNR dB | Hz | Exacto | Omitido | Tiempo | Identidad | FP ruido | FP PSS |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
"""
    return intro + "\n".join(rows) + "\n"


if __name__ == "__main__":
    Path(__file__).with_name("CFO.md").write_text(report(), encoding="ascii")
