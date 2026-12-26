# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge ANGLE una sola vez por bloque con la decision primaria de CONFIRMHOLD."""
import hashlib
from pathlib import Path
import sys

import angle_wire as wire
from angle_wire import PAIRS
import confirmhold_host as prior
from confirmhold_host import CALIBRATION, INVERSE, ORDER, SLOTS
import follow_host
from margin_host import require
from solo_host import check_primary, configure
from truth_metrics import ERRORS

CONTROL = 'anglecheck.json'
SERIES = ('angle_a.json', 'angle_b.json')
OUTPUTS = {CONTROL: '23', **dict.fromkeys(SERIES, ORDER)}
IMAGE = 'angle.bin'
SUMMARY = ('grid', 'cost', 'full', 'si', 'mib', 'dual', 'sched', 'batch', 'gap', 'hyp', 'mask')
TAGS = tuple(key.upper().encode('ascii') + b' ' for key in SUMMARY)
FIELDS = {'index', 'mode', 'inv', 'status', 'trace', 'observer', 'transport', 'ph', 'join', 'qual',
          'anch', 'smt', 'span', 'probe', 'ruse', 'check', 'plan', 'pool', 'bank', 'angle', *SUMMARY}


class AngleRecords(prior.ConfirmHoldRecords):
    """Conserva Y1 y los contadores de CONFIRMHOLD sin habilitar la segunda lectura de SOLO."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['angle'] = dict(packets=[], count=None, err=None)

    def records(self, stream, start):
        """No acepta paquetes ajenos ni otra seccion entre AG1 y el cierre Y1."""
        for line in super().records(stream, start):
            if line.lstrip().startswith(b'AG1'):
                wire.consume(self.row, line)
                continue
            if line.startswith((b'ERR', b'Guru', b'assert', b'READY', b'ESP-ROM')):
                # El lector de fase convierte estos eventos en un fallo del reinicio.
                yield line
                continue
            require(line.startswith(TAGS), 'paquete incompatible con ANGLE')
            require(self.row['angle']['count'] is not None and self.row['transport']['count'] is not None,
                    'secuencia AG1 AG1END Y1 Y1END incompleta')
            yield line


def check_image(path, digest):
    """Exige la misma imagen local antes de recoger o acreditar cada bloque."""
    image = Path(path).with_name(IMAGE)
    require(type(digest) is str and digest.lower() == hashlib.sha256(image.read_bytes()).hexdigest(),
            'SHA256 de angle.bin incorrecto')


def validate(row, index):
    """Audita la ruta primaria y todas las proyecciones sin elegir por el numero de aciertos."""
    try:
        require(isinstance(row, dict) and row.get('status') == 'complete', 'reinicio incompleto')
        require(FIELDS <= row.keys() <= FIELDS | {'lab', 'seconds'} and row['trace'] == [],
                'esquema de sesion incompatible con ANGLE')
        counts = prior.validate(row, index)
        check_primary(row)
        # La validacion anterior ya reconstruyo las dos rondas completas de Y1.
        positions = wire.unpack(row)
        complete = sum(v is not None for v in positions)
        counts.update(AG1=wire.COPIES, completas=complete, ausentes=len(positions)-complete)
        return counts
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro ANGLE no verificable') from exc


def report(path):
    """El control tecnico tiene su propio dictamen independiente de la cadencia."""
    from angle_metrics import report as verdict
    return 0 if verdict(path) else 2


def main(args):
    """Valida los antecedentes antes de acceder al lector y prohibe sustituir un bloque."""
    if len(args) != 3:
        sys.exit('angle_host.py PORT angle.bin {anglecheck.json,angle_a.json,angle_b.json}')
    image, path = map(Path, args[1:])
    order = OUTPUTS.get(path.name)
    require(order is not None, 'archivo ANGLE desconocido')
    require(image.name == IMAGE and image.resolve() == path.with_name(IMAGE).resolve(),
            'se requiere angle.bin en la carpeta de salida')
    require(not path.exists(), 'no se puede sustituir un bloque ANGLE')
    from angle_metrics import prerequisites
    prerequisites(path)
    # FOLLOW crea el archivo en modo exclusivo y guarda cada intento sin reintentos.
    with configure(order):
        return follow_host.run(*args, AngleRecords, validate, report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, *ERRORS) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else 'No se pudo verificar ANGLE')
