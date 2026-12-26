# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera el banco conjunto de sincronizacion y PBCH sin usar radio."""
import argparse
import importlib.util
import io
from pathlib import Path
import sys
import tempfile

import numpy as np

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def local(name, path):
    """Carga la fuente exacta sin importar otros bancos homonimos."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bank = local("joint_bank", HERE / "gen_known.py")
control = local("joint_control", HERE.parent / "microcore_rx/passive_long/diagnostic/sss_control.py")
sss = np.array([1-2*int(bit) for bit in control.reference()[173, 0]])
tones = np.r_[-31:0, 1:32]
n = tones + 31
pss = np.exp(-1j*np.pi*34*n*(n+1)/63)
original = bank.generate


def generate(ports, seg, kind, hz):
    """Mantiene el origen de fase anterior al relleno y preserva todo el PBCH."""
    words, peak = original(ports, seg, kind, hz)
    if bank.PCI != 173 or bank.PAD != 25 or np.any(words[:8025]):
        raise ValueError("Prefijo inesperado")
    joint = words.copy()
    for useful, sequence in ((5560, sss), (6656, pss)):
        t = np.arange(((useful-72)*25+23)//24, ((useful+1024)*25+23)//24)
        spectrum = np.zeros(3200, complex)
        spectrum[tones] = sequence*np.exp(-2j*np.pi*tones*useful/1024)
        iq = np.fft.ifft(spectrum)[3*t % 3200]*3200*6
        iq *= np.exp(2j*np.pi*hz*t/16e6)
        if not np.isfinite(iq).all() or t[-1] >= 8000:
            raise ValueError("Sincronizacion fuera de rango")
        i, q = [np.rint(x).astype(np.int32) for x in (iq.real, iq.imag)]
        peak = max(peak, int(abs(i).max()), int(abs(q).max()))
        if peak > 511:
            raise ValueError("Saturacion ADC")
        joint[t+bank.PAD] = ((i & 1023) << 10) | (q & 1023)
    if not np.array_equal(joint[8025:], words[8025:]):
        raise ValueError("PBCH modificado")
    return joint, peak


def artifacts():
    """Reutiliza el serializador privado y conserva los bytes de la funcion original."""
    data = (HERE / "driftpb_main.c").read_bytes()
    begin = data.index(b"static int find_reference(")
    end = data.index(b"/* Sort only", begin)
    out = io.StringIO()
    bank.generate = generate
    try:
        bank.render(out)
    finally:
        bank.generate = original
    return {"known.inc": out.getvalue().encode("ascii"), "find_known.inc": data[begin:end]}


def write(directory):
    """Prepara ambas salidas antes de reemplazar cada archivo de forma atomica."""
    files = artifacts()
    with tempfile.TemporaryDirectory(dir=directory) as temp:
        for name, content in files.items():
            target = directory / name
            if target.is_symlink() or (target.exists() and not target.is_file()):
                raise ValueError(target)
            (Path(temp) / name).write_bytes(content)
        for name in files:
            (Path(temp) / name).replace(directory / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    write(parser.parse_args().directory)
