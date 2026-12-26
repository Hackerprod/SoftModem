# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge TIDE con el lector de COAST y caracteriza un rechazo sin guardar la linea."""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

from coast_host import CoastRecords
import follow_host
from margin_host import require
import phase_host
from tide_scope import (CALIBRATION, CONTROL, HISTORY, IMAGE, INVERSIONS, ORDER, OUTPUTS, PAIRS,
                        REJECTION, SERIES, SLOTS, advance, check_control, check_diagnostic,
                        check_image, configure, geometry, grid_period, history, original,
                        pin_image, prerequisites, read_series, scope, validate)
from truth_metrics import ERRORS


def classify(line):
    """Distingue los espacios ASCII de otros controles sin normalizar los bytes."""
    if not line:
        return 'vacia'
    if line.count(b' ') == len(line):
        return 'espacios'
    if not line.isascii():
        return 'no_ascii'
    if any(value < 32 or value == 127 for value in line):
        return 'control'
    return 'imprimible'


class TideRecords(CoastRecords):
    """Observa solo el Reader de este reinicio sin alterar los lectores compartidos."""

    def records(self, stream, start):
        """Mide la entrega tras la orden y deja que COAST decida sobre la linea original."""
        entered = phase_host.time.monotonic()
        source = self.cd.records
        latest = None

        def observe(port, origin):
            """Mantiene solo clase e instante de la ultima entrega al lector comun."""
            nonlocal latest
            for line in source(port, origin):
                latest = phase_host.time.monotonic(), classify(line)
                yield line

        # El parche de instancia se retira tambien al cerrar el generador o al fallar.
        with patch.object(self.cd, 'records', observe):
            try:
                for line in super().records(stream, start):
                    latest = None
                    yield line
            except ValueError as exc:
                if exc.args == (REJECTION,) and latest is not None:
                    delivered, kind = latest
                    self.row['diagnostic'] = dict(
                        kind=kind, start_ms=round(1000 * (delivered - start)),
                        records_ms=round(1000 * (delivered - entered)),
                        probe=len(self.row['probe']), c1=len(self.row['coast']['packets']),
                        y1=len(self.row['transport']['packets']))
                raise


def report(path):
    """Resume la integridad del archivo actual sin decidir el contraste entre bloques."""
    data, invalid = read_series(path)
    total = len(data['order'])
    for i, mode in enumerate(data['order']):
        print('TIDE', Path(path).name, 'sesion', i+1, 'modo', mode,
              'FAIL' if i in invalid else 'PASS', invalid.get(i, ''))
    print('Integridad TIDE', 'FAIL' if invalid else 'PASS', f'{total-len(invalid)}/{total}')
    return 2 if invalid else 0


def main(args):
    """Verifica la imagen y las reservas antes de crear la salida exclusiva de FOLLOW."""
    if len(args) != 3:
        sys.exit('tide_host.py PORT coast.bin {tidecheck.json,tide_a.json,tide_b.json}')
    image, path = map(Path, args[1:])
    original(path.name)
    require(image.name == IMAGE and image.resolve() == path.with_name(IMAGE).resolve(),
            'se requiere coast.bin en la carpeta de salida')
    require(not path.exists(), 'no se puede sustituir un bloque TIDE')
    with scope():
        advance()
        prerequisites(path)
        pin_image(path)
        with configure(path.name):
            return follow_host.run(*args, TideRecords, partial(validate, name=path.name), report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, *ERRORS) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else 'No se pudo verificar TIDE')
