# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge las dos fases de CONFIRM con el lector de BOUNDARY sin alterar el transporte."""
from contextlib import redirect_stdout
import hashlib
from io import StringIO
from pathlib import Path
import sys
from unittest.mock import patch

import boundary_host as boundary
import fine_host
import follow_host
from boundary_host import BoundaryRecords, CALIBRATION, CHECK_ORDER, INVERSE, ORDER, SLOTS, validate
from margin_host import require

IMAGE = Path(__file__).with_name('confirm.bin')
CONTROL = 'confirmcheck.json'
SERIES = 'confirm.json'
OUTPUTS = {CONTROL: CHECK_ORDER, SERIES: ORDER}


def configure():
    """El control usa los dos primeros turnos del cruce sin alterar el validador."""
    boundary.configure()
    require((CHECK_ORDER, INVERSE[:len(CHECK_ORDER)], ORDER, INVERSE, CALIBRATION, SLOTS)
            == ('23', '00', '23232323', '00111100', 8, 96), 'plan CONFIRM incorrecto')


def check_image(digest):
    """La huella de cada fase debe coincidir con la misma imagen local."""
    require(type(digest) is str and digest.lower() == hashlib.sha256(IMAGE.read_bytes()).hexdigest(),
            'SHA256 de CONFIRM incorrecto')


def report(path):
    """El lector devuelve el dictamen de la fase que acaba de terminar."""
    from confirm_metrics import report as verdict
    return 0 if verdict(path) else 2


def main(args):
    """Solo la serie independiente requiere un control completo antes de comenzar."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) != 3:
        sys.exit('confirm_host.py PORT confirm.bin {confirmcheck.json,confirm.json} | confirm_host.py OUT.json')
    path = Path(args[2])
    order = OUTPUTS.get(path.name)
    require(order is not None, 'salida esperada confirmcheck.json o confirm.json')
    check_image(hashlib.sha256(Path(args[1]).read_bytes()).hexdigest())
    if path.name == SERIES:
        with redirect_stdout(StringIO()):
            ready = report(path.with_name(CONTROL)) == 0
        require(ready, 'control previo de CONFIRM fallido')
    # FOLLOW conserva cada intento y abre la salida en modo de creacion exclusiva.
    with patch.object(fine_host, 'ORDER', order), patch.object(fine_host, 'INVERSE', INVERSE[:len(order)]):
        return follow_host.run(*args, BoundaryRecords, validate, report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
