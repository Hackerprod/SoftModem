"""Ensayo pareado de sensibilidad en banda base sin modificar el detector."""
from collections import Counter

import numpy as np

if __package__:
    from .lte_sync import detect, fixture
else:
    from lte_sync import detect, fixture


SEED = 20261222
RATE = 1_920_000
CHANNELS = {"directo": (0, 0, 0), "corto": (2, 8, 0.65), "largo": (12, 24, 0.9)}


def measure(channel, hz, snr, repeats=8):
    """Repite los mismos casos en cada celda para aislar el cambio de canal."""
    rng = np.random.default_rng(SEED)
    low, high, gain = CHANNELS[channel]
    counts = Counter()
    for _ in range(repeats):
        for duplex, offset in (("FDD", 146), ("TDD", 421)):
            for half in (0, 1):
                pci = int(rng.integers(504))
                delay = int(rng.integers(1, 501))
                lag = low + int(rng.random() * (high - low + 1))
                phase, echo = np.exp(2j * np.pi * rng.random(2))
                signal = np.pad(fixture(pci, duplex, half, delay), (0, 64))
                # Crea el control sin SSS antes de aplicar el mismo canal.
                only_pss = signal.copy()
                only_pss[:delay + offset - 9] = 0
                for wave in (signal, only_pss):
                    if lag:
                        wave[lag:] += gain * echo * wave[:-lag].copy()
                carrier = phase * np.exp(2j * np.pi * np.arange(signal.size) * hz / RATE)
                real, imag = rng.standard_normal((2, signal.size))
                noise = (real + 1j * imag) * np.sqrt(10 ** (-snr / 10) / 2)
                received = carrier * signal
                expected = (pci, duplex, half, delay + offset)
                found = detect(received + noise)
                if found is None:
                    counts["omitido"] += 1
                elif found == expected:
                    counts["exacto"] += 1
                elif found[:3] == expected[:3]:
                    counts["tiempo"] += 1
                else:
                    counts["identidad"] += 1

                counts["fp_pss"] += int(detect(carrier * only_pss + noise) is not None)
                counts["fp_ruido"] += int(detect(noise) is not None)
    return counts


def report():
    """Imprime conteos, sin imponer un minimo de aciertos al detector."""
    print("# Sensibilidad sintetica LTE")
    print(f"\nSemilla {SEED}. Cada fila contiene 32 pares, 32 negativos de ruido y 32 de PSS sola.")
    print("Fallos = omisiones + errores de tiempo + errores de identidad, duplex o mitad.")
    print("Los controles se reutilizan entre filas. FP cuenta detecciones en cada control negativo.\n")
    print("| Canal | Hz | SNR dB | Aciertos | Fallos | Omisiones | Tiempo | Identidad | FP ruido | FP PSS |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for snr in (6, 0):
        for channel in CHANNELS:
            for hz in (-7500, -3750, 0, 3750, 7500):
                c = measure(channel, hz, snr)
                failures = c["omitido"] + c["tiempo"] + c["identidad"]
                print(f"| {channel} | {hz} | {snr} | {c['exacto']} | {failures} | "
                      f"{c['omitido']} | {c['tiempo']} | {c['identidad']} | "
                      f"{c['fp_ruido']} | {c['fp_pss']} |")


if __name__ == "__main__":
    report()
