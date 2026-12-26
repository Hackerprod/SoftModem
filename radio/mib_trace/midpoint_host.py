# SPDX-License-Identifier: AGPL-3.0-or-later
"""Entrada MIDPOINT para las mismas lineas de difusion publica de TWIN."""
from contextlib import contextmanager
from functools import partial
from pathlib import Path
import sys

import follow_host
from margin_host import require
from midpoint_scope import (CALIBRATION, CONTROL, CPU_MHZ, FIRST_CP, HISTORY, IMAGE,
                            INVERSIONS, ORDER, OUTPUTS, PAIRS, RAW_SAMPLES, SERIES, SLOTS,
                            Window, advance, check_control, check_geometry, check_image, geometry, history, pin_image,
                            scope, validate, window)
from truth_metrics import ERRORS
import twin_host
from twin_host import TwinRecords as MidpointRecords, grid_period, validate_join
import twin_metrics


@contextmanager
def configure(name):
    """Restaura el calendario y JOIN incluso al abortar una lectura anidada."""
    with scope(), twin_host.configure(name):
        yield


def report(path):
    """El codigo de salida refleja la integridad, con el control fuera del contraste."""
    from midpoint_metrics import report as verdict
    return 0 if verdict(path) else 2


def main(args):
    """Comprueba el historial, el control y la imagen antes de crear un archivo exclusivo."""
    if len(args) != 3:
        sys.exit('midpoint_host.py PORT midpoint.bin {midpointcheck.json,midpoint_a.json,midpoint_b.json}')
    image, path = map(Path, args[1:])
    require(path.name in OUTPUTS, 'archivo MIDPOINT desconocido')
    require(image.name == IMAGE and image.resolve() == path.with_name(IMAGE).resolve(),
            'se requiere midpoint.bin en la carpeta de salida')
    require(not path.exists(), 'no se puede sustituir un bloque MIDPOINT')
    with configure(path.name):
        advance()
        twin_metrics.prerequisites(path)
        # Fijar la misma imagen al abrir el control y al comprobar cada bloque.
        pin_image(path)
        return follow_host.run(*args, MidpointRecords, partial(validate, name=path.name), report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, *ERRORS) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else 'No se pudo verificar MIDPOINT')
