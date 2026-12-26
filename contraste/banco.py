"""Contraste exploratorio sobre archivos IQ locales."""
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1] / "investigacion-gps-l1" / "relaciones"
N = 8000
TRIALS = 39


def mask_fft():
    """Redondea cada limite acumulado en unidades de tercios de muestra."""
    mask = np.zeros(N)
    pos = 0
    for length in [250] + [225] * 6:
        mask[round(pos / 3):round((pos + length) / 3)] = 1
        pos += length + 3200
    assert pos == 3 * N
    return np.fft.fft(mask).conj()


MASK = mask_fft()


def read(series):
    """Conserva la vuelta original incluso al excluir archivos saturados."""
    files = sorted((ROOT / series).glob("*.iq"))
    assert len(files) == 54
    data, labels, excluded, index = [], [], {}, {}
    for i, file in enumerate(files):
        seq, center, route, rate = file.stem.split("_")
        raw = np.fromfile(file, dtype=np.int8).reshape(-1, 2)
        assert int(seq) == i + 1 and rate == "16000000" and len(raw) == 2 * N
        clipped = np.any((raw == -128) | (raw == 127), axis=1).mean()
        if clipped > .01:
            excluded[file.name] = float(clipped)
            continue
        label = center + "_" + route
        key = (i // 18 + 1, label)
        assert key not in index
        index[key] = len(data)
        data.append(raw[:, 0] - 1j * raw[:, 1])
        labels.append(label)
    return np.array(data), np.array(labels), excluded, index


def scores(x, offset):
    """Busca en la primera mitad y aplica su fase fija a la segunda."""
    half = x.reshape(-1, 2, N)
    lag = 1066 + offset
    m = N - lag - 1
    left = half[:, :, :m]
    right = (half[:, :, lag:-1] + 2 * half[:, :, lag+1:]) / 3
    product = right * left.conj()
    power = ((abs(left)**2 + abs(right)**2) / 2).mean(axis=-1)
    # Solo la mascara es circular. Los productos fuera del soporte valen cero.
    counts = np.fft.ifft(np.fft.fft(np.ones(m), N) * MASK).real.round()
    inside = np.fft.ifft(np.fft.fft(product, N) * MASK)
    diff = inside - counts * product.mean(axis=-1, keepdims=True)
    score = abs(diff) / np.sqrt(counts * (m - counts) / m) / power[..., None]
    phase = score[:, 0].argmax(axis=-1)
    return score[np.arange(len(x)), 1, phase]


def profiles(f, index):
    """Compara perfiles en dB con soporte comun para ambos signos."""
    db = 10 * np.log10(np.fft.fftshift(abs(f)**2, axes=-1).reshape(len(f), 320, 50).mean(-1))
    result = {}
    for turn in range(1, 4):
        if any((turn, str(c) + '_alt') not in index for c in (2362530, 2363730)):
            result[turn] = None
            continue
        a, b = [db[index[turn, str(c) + "_alt"]] for c in (2362530, 2363730)]
        result[turn] = {d: float(np.corrcoef(a[24:296], b[24+d//50:296+d//50])[0, 1])
                        for d in (-1200, -1000, -800, 800, 1000, 1200)}
    return result


def evaluate(series, seed):
    """Repite cada busqueda con fases independientes y maxima mediana por serie."""
    x, labels, excluded, index = read(series)
    groups = {k: np.flatnonzero(labels == k) for k in sorted(set(labels))}
    assert len(groups) == 18 and min(map(len, groups.values())) >= 2
    f = np.fft.fft(x)
    rng = np.random.default_rng(seed)
    offsets = [-33, 0, 33]

    def medians(data):
        """Resume los valores reservados sin volver a optimizar la fase."""
        values = np.stack([scores(data, d) for d in offsets], axis=1)
        return np.stack([np.median(values[idx], axis=0) for idx in groups.values()])

    observed = medians(x)
    null = []
    for _ in range(TRIALS):
        surrogate = np.fft.ifft(abs(f) * np.exp(2j * np.pi * rng.random(f.shape)))
        null.append(medians(surrogate).max(axis=0))
    p = (1 + (np.array(null)[:, None, :] >= observed).sum(axis=0)) / (TRIALS + 1)
    details = {str(k): dict(n=len(idx), medianas=v.tolist(), p_global=q.tolist())
               for (k, idx), v, q in zip(groups.items(), observed, p)}
    return dict(validas=len(x), excluidas=excluded, grupos=details, ajustes=offsets,
                maximos_nulos=np.array(null).tolist(), perfiles=profiles(f, index))


if __name__ == "__main__":
    results = {s: evaluate(s, 700+i) for i, s in enumerate(("gps01", "gps02", "gps03"))}
    (HERE / "resultados.json").write_text(json.dumps(results, indent=2, allow_nan=False), encoding="utf8")
