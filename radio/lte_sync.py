"""LTE 36.211 6.11, banda base sintetica a 1.92 MS/s, CP normal."""
from functools import lru_cache

import numpy as np

N = 128
BINS = np.r_[-31:0, 1:32]
# Distancia entre inicios utiles SSS y PSS. TDD cruza el primer CP largo.
DISTANCE = {"FDD": 137, "TDD": 412}


def pss(n2):
    """Omite el elemento central de la raiz Zadoff Chu."""
    k = np.r_[0:31, 32:63]
    return np.exp(-1j * np.pi * (25, 29, 34)[n2] * k * (k + 1) / 63)


def sequence(taps):
    """Expande el registro inicial 00001 segun los taps de cada secuencia."""
    x = [0, 0, 0, 0, 1]
    for i in range(26):
        x.append(sum(x[i + t] for t in taps) % 2)
    return 1 - 2 * np.array(x)


S = sequence((2, 0))
C = sequence((3, 0))
Z = sequence((4, 2, 1, 0))


def sss(pci, half):
    """Entrelaza las dos ramas para la primera o segunda mitad de trama."""
    n1, n2 = divmod(pci, 3)
    a = n1 // 30
    q = (n1 + a * (a + 1) // 2) // 30
    m = n1 + q * (q + 1) // 2
    u, v = m % 31, (m % 31 + m // 31 + 1) % 31
    if half:
        u, v = v, u
    k = np.arange(31)
    even = S[(k + u) % 31] * C[(k + n2) % 31]
    odd = S[(k + v) % 31] * C[(k + n2 + 3) % 31] * Z[(k + u % 8) % 31]
    return np.column_stack((even, odd)).ravel()


def symbol(values):
    """Mapea las 62 portadoras sin continua y normaliza a potencia media uno."""
    bins = np.zeros(N, complex)
    bins[BINS] = values
    return np.fft.ifft(bins) * N / np.sqrt(62)


def fixture(pci, duplex, half=0, delay=0):
    """Inserta ambos simbolos con sus prefijos y deja vacios los intermedios."""
    if not 0 <= pci < 504 or half not in (0, 1) or delay < 0:
        raise ValueError("Parametros LTE invalidos")
    gap = DISTANCE[duplex]
    data = np.zeros(delay + gap + 9 + N, complex)
    for start, values in [(delay, sss(pci, half)), (delay + gap, pss(pci % 3))]:
        wave = symbol(values)
        data[start:start + N + 9] = np.r_[wave[-9:], wave]
    return data


@lru_cache(maxsize=3)
def bank(n2):
    """Agrupa candidatos por mitad y grupo de identidad."""
    return np.array([sss(3 * i + n2, h) for h in range(2) for i in range(168)])


def detect(samples, threshold=0.65):
    """Busca un par aislado completo y devuelve PCI, duplex, mitad e inicio util PSS."""
    x = np.asarray(samples, dtype=complex)
    if len(x) < min(DISTANCE.values()) + 9 + N:
        return None
    energy = np.convolve(abs(x)**2, np.ones(N), 'valid')
    best = 0
    result = None
    for n2 in range(3):
        corr = abs(np.correlate(x, symbol(pss(n2)))) / np.sqrt(N * np.maximum(energy, 1e-30))
        t = int(corr.argmax())
        if corr[t] < threshold:
            continue
        for duplex, gap in DISTANCE.items():
            start = t - gap
            if start < 9:
                continue
            y = np.fft.fft(x[start:start + N])[BINS]
            scores = abs(bank(n2) @ y) / max(np.linalg.norm(y) * np.sqrt(62), 1e-30)
            i = int(scores.argmax())
            joint = corr[t] * scores[i]
            if scores[i] >= threshold and joint > best:
                best = joint
                result = (3 * (i % 168) + n2, duplex, i // 168, t)
    return result
