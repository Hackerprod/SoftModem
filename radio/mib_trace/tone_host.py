# SPDX-License-Identifier: AGPL-3.0-or-later
"""Usa el formato BOUNDARY para dos controles y ocho reinicios distintos de TONE."""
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

IMAGE = Path(__file__).with_name('tone.bin')
CONTROL = 'tonecheck.json'
SERIES = 'tone.json'
OUTPUTS = {CONTROL: CHECK_ORDER, SERIES: ORDER}


def configure():
    """Comprueba el plan antes de asignar una inversion a cada reinicio."""
    boundary.configure()
    require((ORDER, INVERSE, SLOTS, CALIBRATION, CHECK_ORDER, INVERSE[:len(CHECK_ORDER)])
            == ('23232323', '00111100', 96, 8, '23', '00'), 'plan TONE incorrecto')


def check_image(digest):
    """Ambas fases deben corresponder al mismo binario local de TONE."""
    require(type(digest) is str and digest.lower() == hashlib.sha256(IMAGE.read_bytes()).hexdigest(),
            'SHA256 de TONE incorrecto')


def report(path):
    """Conserva el informe de transporte sin cambiar las condiciones de seleccion."""
    require(Path(path).name in OUTPUTS, 'archivo TONE desconocido')
    with patch.object(boundary, 'OUTPUTS', OUTPUTS), patch.object(boundary, 'check_image', check_image):
        return boundary.report(path)


def main(args):
    """Comprueba el control antes de abrir una serie sin sustitucion ni reintentos."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) != 3:
        sys.exit('tone_host.py PORT tone.bin {tonecheck.json,tone.json} | tone_host.py OUT.json')
    path = Path(args[2])
    order = OUTPUTS.get(path.name)
    require(order is not None, 'salida esperada tonecheck.json o tone.json')
    check_image(hashlib.sha256(Path(args[1]).read_bytes()).hexdigest())
    if path.name == SERIES:
        # El analisis detallado queda disponible con tone_metrics.py tonecheck.json.
        from tone_metrics import report as verdict
        with redirect_stdout(StringIO()):
            enabled = verdict(path.with_name(CONTROL))
        require(enabled, 'control previo de TONE fallido')
    with patch.object(fine_host, 'ORDER', order), patch.object(fine_host, 'INVERSE', INVERSE[:len(order)]):
        return follow_host.run(*args, BoundaryRecords, validate, report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
