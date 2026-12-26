# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge PACED con el mismo lector acumulativo y el mismo plazo de MIDPOINT."""
from contextlib import contextmanager
from functools import partial
from pathlib import Path
import sys

import follow_host
from margin_host import require
import midpoint_host as previous
from midpoint_host import MidpointRecords as PacedRecords, grid_period, validate_join
from paced_scope import (CALIBRATION, CONTROL, CPU_MHZ, FIRST_CP, HISTORY, IMAGE, INVERSIONS,
                         ORDER, OUTPUTS, PAIRS, RAW_SAMPLES, SERIES, SLOTS, Window, advance,
                         check_control, check_geometry, check_image, geometry, history, pin_image,
                         scope, validate, window)
from truth_metrics import ERRORS
import twin_metrics


@contextmanager
def configure(name):
    """Instala las etiquetas antes del calendario y conserva el orden incluso al fallar."""
    with scope(), previous.configure(name):
        yield


def report(path):
    """Entrega a FOLLOW el resultado tecnico del archivo recien guardado."""
    from paced_metrics import report as verdict
    return 0 if verdict(path) else 2


def main(args):
    """Comprueba procedencia y calendario antes de la creacion exclusiva de cada archivo."""
    if len(args) != 3:
        sys.exit('paced_host.py PORT paced.bin {pacedcheck.json,paced_a.json,paced_b.json}')
    image, path = map(Path, args[1:])
    require(path.name in OUTPUTS, 'archivo PACED desconocido')
    require(image.name == IMAGE and image.resolve() == path.with_name(IMAGE).resolve(),
            'se requiere paced.bin en la carpeta de salida')
    require(not path.exists(), 'no se puede sustituir un bloque PACED')
    with configure(path.name):
        advance()
        twin_metrics.prerequisites(path)
        pin_image(path)
        return follow_host.run(*args, PacedRecords, partial(validate, name=path.name), report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, *ERRORS) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else 'No se pudo verificar PACED')
