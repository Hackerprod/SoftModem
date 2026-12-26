# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera vectores sinteticos de PBCH para el banco sin radio."""
import argparse
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

# Importar la referencia sin escribir caches en el arbol de origen.
sys.dont_write_bytecode = True
OFFLINE = Path(__file__).resolve().parents[1] / "microcore_rx/passive_long/pbch_offline"
sys.path.insert(0, str(OFFLINE))
from iq_known.freeze import synth
from vectors import encode, gold

PCI = 173
SAMPLES = 13000
PAD = 25
CONFIGS = ((1, 0), (2, 3), (4, 1))
FREQUENCIES = (0, 3000, -3000, 4000, -4000)
CHANNELS = {
    1: (1+0j, 0j),
    2: (1+0j, 0.5j),
    4: (0.8+0.2j, -0.3+0.6j, 0.4-0.5j, -0.6-0.3j),
}


def pilots(symbol):
    """Selecciona las cien referencias centrales del segundo slot."""
    seed = 1024 * (15 + symbol - 7) * (2 * PCI + 1) + 2 * PCI + 1
    signs = 1 - 2 * np.array(gold(seed)[120:320])
    return (signs[::2] + 1j * signs[1::2]) / np.sqrt(2)


def generate(ports, seg, kind, hz):
    """Adapta iq_known/freeze.py y extiende la matriz a cuatro puertos."""
    payload = ((3 << 21) | (1 << 20) | (2 << 18) | (137 << 10)).to_bytes(3, "big")
    bits = encode(payload, ports, seg, PCI, 5 if kind == "bad_crc" else None)
    signs = np.array([1 if b == "+" else -1 for b in bits])
    data = (signs[::2] + 1j * signs[1::2]) / np.sqrt(2)
    channels = CHANNELS[ports]
    iq = np.zeros(SAMPLES, complex)
    edge = 7680
    cursor = 0
    bins = np.r_[-300:0, 1:301]
    for symbol in range(7, 11):
        grid = np.zeros(600, complex)
        # En el simbolo ocho los puertos dos y tres invierten el peine.
        if symbol == 7 or (symbol == 8 and ports == 4):
            p, q = (0, 1) if symbol == 7 else (3, 2)
            ref = pilots(symbol)
            grid[PCI % 6::6] = channels[p] * ref
            grid[(PCI + 3) % 6::6] = channels[q] * ref
        keys = [k for k in range(264, 336) if symbol > 8 or k % 3 != PCI % 3]
        for a, b in zip(keys[::2], keys[1::2]):
            # FSTD alterna las parejas cero dos y uno tres.
            if ports == 4:
                pair = (cursor // 2) % 2
                h, g = channels[pair], channels[pair + 2]
            else:
                h, g = channels
            x, y = data[cursor:cursor+2]
            grid[a] = h*x - g*y.conjugate()
            grid[b] = h*y + g*x.conjugate()
            cursor += 2
        # Evaluar la serie de Fourier directamente en la rejilla de 16 MHz.
        useful = edge + (80 if symbol == 7 else 72)
        t = np.arange((edge*25+23)//24, ((useful+1024)*25+23)//24)
        spectrum = np.zeros(3200, complex)
        spectrum[bins] = grid * np.exp(-2j*np.pi*bins*useful/1024)
        iq[t] = np.fft.ifft(spectrum)[3*t % 3200] * 3200 * 6
        edge = useful + 1024
    iq *= np.exp(2j*np.pi*hz*np.arange(len(iq))/16e6)
    if cursor != 240 or not np.isfinite(iq).all():
        raise ValueError("Muestras invalidas")
    i, q = [np.rint(x).astype(np.int32) for x in (iq.real, iq.imag)]
    peak = int(max(abs(i).max(), abs(q).max()))
    if peak > 511:
        raise ValueError(f"Saturacion ADC {peak}")
    words = (((i & 1023) << 10) | (q & 1023)).astype("<u4")
    if ports <= 2 and words.tobytes() != synth(kind, ports, seg, hz)[0]:
        raise ValueError(f"Diferencia con freeze.py {ports} {seg} {kind} {hz}")
    return np.pad(words, (PAD, 0)), peak


def render(out):
    """Emite un solo arreglo constante con metadatos para cada vector."""
    out.write(f"enum {{ known_pci = {PCI}, known_pad = {PAD}, known_n = {PAD+SAMPLES} }};\n")
    out.write("struct known_case { int ports, seg, bad_crc, cfo; uint32_t words[known_n]; };\n")
    out.write("static const struct known_case cases[] = {\n")
    digest = sha256()
    peaks = []
    for ports, seg in CONFIGS:
        for kind in ("valid", "bad_crc"):
            for hz in FREQUENCIES:
                words, peak = generate(ports, seg, kind, hz)
                digest.update(words.tobytes())
                peaks.append(peak)
                out.write("    {%d, %d, %d, %d, {\n" % (ports, seg, kind == "bad_crc", hz))
                for i in range(0, len(words), 16):
                    out.write("        " + ",".join(map(str, words[i:i+16])) + ",\n")
                out.write("    }},\n")
    out.write("};\n")
    print(f"cases={len(peaks)} peak={max(peaks)} padded_le32_sha256={digest.hexdigest()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    with output.open("w", encoding="ascii", newline="\n") as stream:
        render(stream)
