# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge COAST una vez por reinicio sin guardar texto libre ni contenido de difusion."""
from functools import partial
from pathlib import Path
import sys

import angle_host
from coast_scope import (CALIBRATION, CONTROL, CPU_MHZ, FIRST_CP, HISTORY, IMAGE, INVERSIONS,
                         ORDER, OUTPUTS, PAIRS, RAW_SAMPLES, SERIES, SLOTS, Window, advance,
                         check_control, check_coverage, check_geometry, check_image, configure,
                         geometry, grid_period, history, pin_image, prerequisites, scope,
                         validate, validate_join, window)
import coast_wire as wire
import confirmhold_host as prior
import follow_host
from margin_host import require
from truth_metrics import ERRORS


class CoastRecords(prior.ConfirmHoldRecords):
    """Conserva las dos rondas C1 y delega el transporte Y1 y los sondeos al lector comun."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['coast'] = dict(packets=[], count=None, err=None)

    def records(self, stream, start):
        """Solo admite los contadores previstos despues de los dos cierres."""
        for line in super().records(stream, start):
            if line.lstrip().startswith(b'C1'):
                if line.startswith(b'C1 '):
                    require(len(self.row['probe']) == 4, 'sondeos incompletos antes de C1')
                wire.consume(self.row, line)
                continue
            if line.startswith((b'ERR', b'Guru', b'assert', b'READY', b'ESP-ROM')):
                yield line
                continue
            require(line.startswith(angle_host.TAGS), 'paquete incompatible con COAST')
            require(self.row['coast']['count'] is not None and self.row['transport']['count'] is not None,
                    'secuencia C1 C1END Y1 Y1END incompleta')
            yield line


def report(path):
    """Devuelve la integridad tecnica del bloque sin seleccionar por sus aciertos."""
    from coast_metrics import report as verdict
    return 0 if verdict(path) else 2


def main(args):
    """Comprueba los antecedentes antes de la creacion exclusiva y del acceso al puerto."""
    if len(args) != 3:
        sys.exit('coast_host.py PORT coast.bin {coastcheck.json,coast_a.json,coast_b.json}')
    image, path = map(Path, args[1:])
    require(path.name in OUTPUTS, 'archivo COAST desconocido')
    require(image.name == IMAGE and image.resolve() == path.with_name(IMAGE).resolve(),
            'se requiere coast.bin en la carpeta de salida')
    require(not path.exists(), 'no se puede sustituir un bloque COAST')
    with scope():
        advance()
        prerequisites(path)
        pin_image(path)
        with configure(path.name):
            return follow_host.run(*args, CoastRecords, partial(validate, name=path.name), report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, *ERRORS) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else 'No se pudo verificar COAST')
