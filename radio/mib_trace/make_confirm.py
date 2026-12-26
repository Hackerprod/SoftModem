# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera CONFIRM con una pausa por linea Y1 solo al final del barrido."""
from hashlib import sha256
from pathlib import Path
import sys

import make_boundary
import make_scratch
from make_gap import once


DUAL_SHA256 = 'd7257cf1516fe7807c9fc47e6d1d53008bf44e5631d6d0d6a96666536c4aa4d4'
DUAL_DL_SHA256 = '15bf5b2eb397643a3d2e6d2d5dd36c2f97e10c662a8a23c16d0912b48123cbf3'
BOUNDARY_SHA256 = '868e93109ad822378d360b14cc8d23552c4e5859cd7cc190175ad72c868b39f2'
DL_SHA256 = '8c8f0d9ac7817ec85826deb58e866a309abce15a90733a007b81969c69d663cf'
CONFIRM_SHA256 = '5c19f9302253dde52e49e2125bb443e47b5bcaf5ba8b5013b2067602b8cad2bf'


def checked(data, expected, name):
    """Rechazar cualquier cambio de bytes antes de escribir los destinos."""
    if sha256(data).hexdigest() != expected:
        raise ValueError('Huella distinta en ' + name)
    return data


def source(path, expected):
    """Comprobar la entrada DUAL en disco antes de normalizar sus lineas."""
    data = checked(path.read_bytes(), expected, path.name)
    return data.decode('utf8').replace('\r\n', '\n')


def encoded(text):
    """Conservar los finales CRLF de BOUNDARY en cualquier plataforma."""
    return text.replace('\n', '\r\n').encode('utf8')


def confirm(text):
    """Ceder un tick tras cada intento de salida incluso al cerrar ambas rondas."""
    base = make_boundary.boundary(text)
    checked(encoded(base), BOUNDARY_SHA256, 'BOUNDARY app_main.c')
    # Solo cambia la condicion de espera de span_report tras terminar las capturas.
    emit = '                if (!y1_emit(i, round)) errors++;\n'
    wait = '                if ((i & 3) == 3 && (!round || i + 1 < phase_count)) vTaskDelay(1);'
    return once(base, emit + wait, emit + '                vTaskDelay(1);')


def stage(args):
    """Validar el unico cambio de la aplicacion y la identidad del enlace descendente."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    app = confirm(source(src, DUAL_SHA256))
    phy = make_scratch.downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), CONFIRM_SHA256, 'CONFIRM app_main.c')
    dl_bytes = checked(encoded(phy), DL_SHA256, 'BOUNDARY dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
