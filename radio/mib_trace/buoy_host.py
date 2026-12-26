# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge BUOY con el mismo lector de F1 C1 e Y1 y sin reintentar reinicios."""
from functools import partial
from pathlib import Path
import sys

from buoy_scope import (CONTROL, HISTORY, IMAGE, INVERSIONS, OUTPUTS, SERIES, advance,
                        check_control, configure, history, original, pin_image, prerequisites,
                        read_series, scope, validate)
from focal_host import FocalRecords
import follow_host
from margin_host import require
from truth_metrics import ERRORS


def report(path):
    """Devuelve el estado del archivo actual sin decidir por el numero de aciertos."""
    data, invalid = read_series(path)
    total = len(data['order'])
    for i, mode in enumerate(data['order']):
        print('BUOY', Path(path).name, 'sesion', i+1, 'modo', mode,
              'FAIL' if i in invalid else 'PASS', invalid.get(i, ''))
    print('Integridad BUOY', 'FAIL' if invalid else 'PASS', f'{total-len(invalid)}/{total}')
    return 2 if invalid else 0


def main(args):
    """Verifica orden y antecedentes antes de la creacion exclusiva que precede al puerto."""
    if len(args) != 3:
        print('buoy_host.py PORT buoy.bin {buoycheck.json,buoy_a.json,buoy_b.json}', file=sys.stderr)
        return 2
    image, path = map(Path, args[1:])
    original(path.name)
    require(image.name == IMAGE and image.resolve() == path.with_name(IMAGE).resolve(),
            'se requiere buoy.bin en la carpeta de salida')
    with scope():
        require(not path.exists(), 'no se puede sustituir un bloque BUOY')
        names = (CONTROL, *SERIES)
        require(not any(path.with_name(k).exists() for k in names[names.index(path.name)+1:]),
                'ya existe un bloque BUOY posterior')
        advance()
        prerequisites(path)
        pin_image(path)
        with configure(path.name):
            return follow_host.run(*args, FocalRecords, partial(validate, name=path.name), report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, RecursionError, *ERRORS):
        print('No se pudo verificar BUOY antes o despues del registro.', file=sys.stderr)
        sys.exit(2)
