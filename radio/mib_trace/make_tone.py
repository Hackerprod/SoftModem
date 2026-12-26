# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera TONE a partir de las dos fuentes DUAL y verifica la base BOUNDARY."""
from hashlib import sha256
from pathlib import Path
import sys

import make_boundary
import make_scratch
import tone_phy


# Las dos huellas corresponden a los archivos de BOUNDARY con finales de linea CRLF.
APP_SHA256 = '868e93109ad822378d360b14cc8d23552c4e5859cd7cc190175ad72c868b39f2'
DL_SHA256 = '8c8f0d9ac7817ec85826deb58e866a309abce15a90733a007b81969c69d663cf'


def _bytes(text):
    """Reproducir los mismos bytes tambien al generar fuera de Windows."""
    return text.replace('\n', '\r\n').encode('utf8')


def _check(text, expected):
    """Abortar antes de escribir si la fuente de referencia ha cambiado."""
    if sha256(_bytes(text)).hexdigest() != expected:
        raise ValueError('La fuente generada no corresponde a BOUNDARY')


def downlink(source):
    """Aplicar el contraste solo a la ruta verificada de SI publica."""
    baseline = make_scratch.downlink(source)
    _check(baseline, DL_SHA256)
    return tone_phy.transform(baseline)


def stage(args):
    """Conservar la aplicacion completa y validar ambos textos antes de guardarlos."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    app = make_boundary.boundary(src.read_text(encoding='utf8'))
    _check(app, APP_SHA256)
    phy = downlink(dl.read_text(encoding='utf8'))
    dst.write_bytes(_bytes(app))
    dst_dl.write_bytes(_bytes(phy))


if __name__ == '__main__':
    stage(sys.argv[1:])
