# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge GAIN una sola vez por bloque con los vetos de la ruta primaria de ANGLE."""
from collections import Counter
from contextlib import contextmanager
from functools import partial
import hashlib
from pathlib import Path
import sys
from unittest.mock import patch

import angle_host
import confirmhold_host as prior
from confirmhold_host import CALIBRATION, ORDER, SLOTS
import fine_host
import follow_host
import gain_wire as wire
from gain_wire import PAIRS
from margin_host import require
import reusehold_host
from solo_host import check_primary
from truth_metrics import ERRORS

CONTROL = 'gaincheck.json'
SERIES = ('gain_a.json', 'gain_b.json')
OUTPUTS = {CONTROL: '23', **dict.fromkeys(SERIES, ORDER)}
INVERSIONS = {CONTROL: '00', SERIES[0]: '0011', SERIES[1]: '1100'}
IMAGE = 'gain.bin'
FIELDS = (angle_host.FIELDS - {'angle'}) | {'gain'}


class GainRecords(prior.ConfirmHoldRecords):
    """Aparta G1 antes de Y1 sin admitir las observaciones de otras series."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['gain'] = dict(packets=[], count=None, err=None)

    def records(self, stream, start):
        """Los eventos de placa siguen la ruta habitual de rechazo de PH."""
        for line in super().records(stream, start):
            if line.lstrip().startswith(b'G1'):
                if line.startswith(b'G1 '):
                    require(len(self.row['probe']) == 4, 'sondeos incompletos antes de G1')
                wire.consume(self.row, line)
                continue
            if line.startswith((b'ERR', b'Guru', b'assert', b'READY', b'ESP-ROM')):
                yield line
                continue
            require(line.startswith(angle_host.TAGS), 'paquete incompatible con GAIN')
            require(self.row['gain']['count'] is not None and self.row['transport']['count'] is not None,
                    'secuencia G1 G1END Y1 Y1END incompleta')
            yield line


@contextmanager
def configure(name):
    """Restaura siempre el calendario del lector y la inversion del auditor de TRACKED."""
    require(name in OUTPUTS and (ORDER, SLOTS, CALIBRATION, PAIRS) == ('2323', 104, 8, 48),
            'calendario GAIN incorrecto')
    order, inverse = OUTPUTS[name], INVERSIONS[name]
    # El comando y el auditor usan modulos distintos. PROBE consulta la inversion de la fila.
    with prior.configure(), patch.object(fine_host, 'ORDER', order), \
            patch.object(fine_host, 'INVERSE', inverse), patch.object(reusehold_host, 'INVERSE', inverse):
        yield


def check_image(path, digest):
    """Exige la huella del mismo binario local para control y ambos bloques."""
    image = Path(path).with_name(IMAGE)
    require(type(digest) is str and digest.lower() == hashlib.sha256(image.read_bytes()).hexdigest(),
            'SHA256 de gain.bin incorrecto')


def validate(row, index, name):
    """Audita la pareja e inversion previstas sin cambiar la fila ni consultar el exito."""
    try:
        require(name in OUTPUTS and type(index) is int and 0 <= index < len(OUTPUTS[name]),
                'indice GAIN fuera del plan')
        require(isinstance(row, dict) and row.get('status') == 'complete', 'reinicio incompleto')
        require(FIELDS <= row.keys() <= FIELDS | {'lab', 'seconds'} and row['trace'] == []
                and type(row['plan']) is int, 'esquema de sesion incompatible con GAIN')
        require(all(isinstance(row[k], dict) and all(type(v) is int for v in row[k].values())
                    for k in angle_host.SUMMARY), 'contadores GAIN no enteros')
        require(type(row['inv']) is int and row['inv'] == int(INVERSIONS[name][index]),
                'inversion GAIN fuera del plan')
        with configure(name):
            counts = prior.validate(row, index)
        check_primary(row)
        # SPAN valida la paridad de ambas posiciones aun cuando no haya asignacion.
        balance = Counter((wire.weighted(j, row['inv']), row['span'][CALIBRATION+2*j]['parity'])
                          for j in range(PAIRS))
        require(balance == {(w, p): 12 for w in (False, True) for p in (0, 1)},
                'desequilibrio de brazos o paridad GAIN')
        positions = wire.unpack(row)
        present = sum(v is not None for v in positions)
        counts.update(G1=wire.COPIES, completas=present, ausentes=len(positions)-present)
        return counts
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro GAIN no verificable') from exc


def report(path):
    """El codigo de salida refleja el control, el bloque A o la seleccion final."""
    from gain_metrics import report as verdict
    return 0 if verdict(path) else 2


def main(args):
    """Verifica el historial antes de abrir el puerto y evita reemplazar intentos."""
    if len(args) != 3:
        sys.exit('gain_host.py PORT gain.bin {gaincheck.json,gain_a.json,gain_b.json}')
    image, path = map(Path, args[1:])
    require(path.name in OUTPUTS, 'archivo GAIN desconocido')
    require(image.name == IMAGE and image.resolve() == path.with_name(IMAGE).resolve(),
            'se requiere gain.bin en la carpeta de salida')
    require(not path.exists(), 'no se puede sustituir un bloque GAIN')
    from gain_metrics import prerequisites
    prerequisites(path)
    # FOLLOW crea el archivo de forma exclusiva y persiste incluso los intentos fallidos.
    with configure(path.name):
        return follow_host.run(*args, GainRecords, partial(validate, name=path.name), report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, *ERRORS) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else 'No se pudo verificar GAIN')
