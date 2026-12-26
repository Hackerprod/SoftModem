# SPDX-License-Identifier: AGPL-3.0-or-later
"""Control de software FSTD con inicio y CFO conocidos. No certifica conformidad."""
import importlib.util
from pathlib import Path
import sys

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
BANK = HERE.parent / "microcore_rx/passive_long/pbch_offline"


def load_local(name, path):
    """Carga un archivo concreto para evitar confundir modulos homonimos."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reference(symbol, pci):
    """Registros de iq_known/bench.py signs sin usar gold del generador."""
    a = 1
    b = (1024 * (15 + symbol) + 1) * (2 * pci + 1)
    values = []
    for t in range(1920):
        if t >= 1720:
            values.append(1 - 2 * ((a ^ b) & 1))
        a = (a >> 1) | (((a ^ (a >> 3)) & 1) << 30)
        b = (b >> 1) | (((b ^ (b >> 1) ^ (b >> 2) ^ (b >> 3)) & 1) << 30)
    i, q = np.array(values).reshape(-1, 2).T
    return (i + 1j*q) / np.sqrt(2)


def recover(words, hz, pci):
    """Extiende la FFT y la inversion de iq_known/bench.py a cuatro canales."""
    if words.shape != (13025,) or np.any(words[:25]):
        raise ValueError("Relleno o longitud incorrecta")
    w = words.astype(np.int64)
    iq = ((w >> 10) + 512) % 1024 - 512 + 1j*((w + 512) % 1024 - 512)
    t = 24 + 7760 + np.arange(4)[:, None]*1096 + np.arange(1024)
    samples = np.interp(t*25/24, np.arange(len(w)), iq)
    samples *= np.exp(-2j*np.pi*hz*(t-24)/15360000)
    grid = np.fft.fft(samples)[:, np.r_[-300:0, 1:301]]

    # Orden de puertos cero uno dos tres con peines invertidos en el segundo simbolo.
    pilots = [reference(l, pci) for l in (0, 1)]
    channels = []
    for symbol, shift in ((0, 0), (0, 3), (1, 3), (1, 0)):
        coords = np.arange((pci+shift) % 6, 600, 6)
        estimates = grid[symbol, coords] / pilots[symbol]
        channels.append(np.interp(np.arange(600), coords, estimates))

    soft = []
    for symbol in range(4):
        indices = np.arange(264, 336)
        if symbol < 2:
            indices = indices[(indices-pci) % 3 != 0]
        for group in indices.reshape(-1, 4):
            for pair, p, q in ((group[:2], 0, 2), (group[2:], 1, 3)):
                h, g = (channels[k][pair].mean() for k in (p, q))
                r, s = grid[symbol, pair]
                matrix = [[h, -g], [g.conjugate(), h.conjugate()]]
                x, yc = np.linalg.solve(matrix, [r, s.conjugate()])
                soft.extend((x.real, x.imag, yc.real, -yc.imag))
    return np.asarray(soft)


def main():
    """Contrasta cada signo incluso cuando se altera el CRC antes de codificar."""
    gen = load_local("known_generator", HERE / "gen_known.py")
    vectors = load_local("known_vectors", BANK / "vectors.py")
    if (Path(sys.modules["vectors"].__file__).resolve() != BANK / "vectors.py"
            or Path(sys.modules["iq_known.freeze"].__file__).resolve() != BANK / "iq_known/freeze.py"):
        raise ImportError("Origen ambiguo del banco")
    errors = 0
    total = 0
    for kind, flip in (("valid", None), ("bad_crc", 5)):
        expected = vectors.encode(bytes.fromhex("7a2400"), 4, 1, 173, flip)
        signs = np.array([1 if c == "+" else -1 for c in expected])
        for hz in (0, 3000, -3000, 4000, -4000):
            words, _ = gen.generate(4, 1, kind, hz)
            soft = recover(words, hz, 173)
            if signs.shape != (480,) or soft.shape != (480,) or not np.isfinite(soft).all():
                raise ValueError("Simbolos incompletos o no finitos")
            signed = soft * signs
            wrong = np.count_nonzero(signed <= 0)
            total += len(soft)
            errors += wrong
            print(f"{kind} hz={hz} errors={wrong}/480 min_signed={signed.min():.6f}")
    print(f"errors={errors}/{total}")
    return int(errors != 0)


if __name__ == "__main__":
    raise SystemExit(main())
