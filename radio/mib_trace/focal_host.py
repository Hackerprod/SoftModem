# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge las dos rondas F1 con el diagnostico local y la persistencia de TIDE."""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

from focal_scope import (CALIBRATION, CONTROL, HISTORY, IMAGE, INVERSIONS, ORDER, OUTPUTS, PAIRS,
                         REJECTION, SERIES, SLOTS, advance, check_control, check_diagnostic,
                         check_image, configure, geometry, grid_period, history, original,
                         pin_image, prerequisites, read_series, scope, validate)
import focal_wire as wire
import follow_host
from margin_host import require
from tide_host import TideRecords, classify
from truth_metrics import ERRORS


class _Y1Gate:
    """El lector interno consume Y1 antes de que COAST reciba las lineas restantes."""

    def __init__(self, sweep, row):
        self.sweep = sweep
        self.row = row
        self.transport = sweep.transport

    def add(self, encoded):
        """Incluso una copia Y1 danada requiere las dos rondas F1 ya cerradas."""
        wire.check_closed(self.row)
        return self.sweep.add(encoded)

    def finish(self, count, err):
        """Un cierre Y1 sin paquetes tampoco puede omitir F1."""
        wire.check_closed(self.row)
        return self.sweep.finish(count, err)


class FocalRecords(TideRecords):
    """Filtra F1 solo para el lector local y conserva el diagnostico original de TIDE."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['focal'] = dict(packets=[], count=None, err=None)

    def records(self, stream, start):
        """Restaura los dos metodos de lectura al terminar, al cerrar y ante cualquier veto."""
        source = self.cd.records

        def separate(port, origin):
            """COAST recibe C1 sin cambios y ninguna linea de F1 se entrega como texto libre."""
            for line in source(port, origin):
                if line.lstrip().startswith(b'F1'):
                    wire.consume(self.row, line)
                else:
                    yield line

        gate = _Y1Gate(self.cd.sweep, self.row)
        with patch.object(self.cd, 'sweep', gate), patch.object(self.cd, 'records', separate):
            yield from super().records(stream, start)


def report(path):
    """El estado de salida refleja todos los reinicios exigidos por el archivo."""
    data, invalid = read_series(path)
    total = len(data['order'])
    for i, mode in enumerate(data['order']):
        print('FOCAL', Path(path).name, 'sesion', i+1, 'modo', mode,
              'FAIL' if i in invalid else 'PASS', invalid.get(i, ''))
    print('Integridad FOCAL', 'FAIL' if invalid else 'PASS', f'{total-len(invalid)}/{total}')
    return 2 if invalid else 0


def main(args):
    """Valida el plan y la imagen antes de la creacion exclusiva y la lectura."""
    if len(args) != 3:
        sys.exit('focal_host.py PORT focal.bin {focalcheck.json,focal_a.json,focal_b.json}')
    image, path = map(Path, args[1:])
    original(path.name)
    require(image.name == IMAGE and image.resolve() == path.with_name(IMAGE).resolve(),
            'se requiere focal.bin en la carpeta de salida')
    require(not path.exists(), 'no se puede sustituir un bloque FOCAL')
    with scope():
        advance()
        prerequisites(path)
        pin_image(path)
        with configure(path.name):
            return follow_host.run(*args, FocalRecords, partial(validate, name=path.name), report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, *ERRORS) as exc:
        print(str(exc) if isinstance(exc, ValueError) else 'No se pudo verificar FOCAL', file=sys.stderr)
        sys.exit(2)
