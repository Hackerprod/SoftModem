# SPDX-License-Identifier: AGPL-3.0-or-later
"""Conserva el cierre de TRUTH y verifica los indicadores de reserva de BOUNDARY."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch

import balance_metrics
import fine_host
import follow_host
import trclose_host
import truth_host
from margin_host import require
from truth_host import CALIBRATION, INVERSE, ORDER, SLOTS, configure

IMAGE = Path(__file__).with_name('boundary.bin')
CHECK_ORDER = ORDER[:2]
OUTPUTS = {'boundarycheck.json': CHECK_ORDER, 'boundary.json': ORDER}
FIELDS = ('begin', 'finish', 'ready')
LINE = re.compile(rb'BND begin=(0|[1-9][0-9]?) finish=(0|[1-9][0-9]?) ready=([01])')
MASKS = (15, 31)


def valid_indicators(fields):
    """Solo admite los cinco bits de reserva y el indicador de cierre."""
    return (isinstance(fields, dict) and set(fields) == set(FIELDS)
            and all(type(v) is int and 0 <= v <= (1 if k == 'ready' else 31)
                    for k, v in fields.items()))


class BoundaryRecords(trclose_host.ClosureRecords):
    """Conserva BALANCE y la copia del cierre anterior a cualquier veto de TRUTH."""

    def records(self, stream, start):
        """TRUTH rechaza toda intercalacion entre el primer TR1 y su cierre."""
        for line in super().records(stream, start):
            if line.lstrip().startswith(b'BND'):
                require('boundary' not in self.row and 'truth' not in self.row,
                        'BND fuera de orden o duplicado')
                match = LINE.fullmatch(line)
                require(match is not None, 'formato BND invalido')
                fields = dict(zip(FIELDS, map(int, match.groups()), strict=True))
                require(valid_indicators(fields), 'indicadores BND fuera de rango')
                self.row['boundary'] = fields
                continue
            # El lector interior consume todos los TR1 y TR1END antes de volver a emitir.
            if 'truth' in self.row:
                require('boundary' in self.row, 'falta BND antes de TR1')
            else:
                require('boundary' not in self.row, 'se esperaba TR1 o TR1END tras BND')
            yield line


def audit_boundary(row):
    """Contrasta la reserva y el cierre guardado con TR1 y la longitud real de Y1."""
    fields, closure, saved = (row.get(k) for k in ('boundary', 'closure', 'truth'))
    require(valid_indicators(fields), 'esquema BND invalido')
    require(isinstance(saved, dict) and isinstance(saved.get('packets'), list)
            and isinstance(closure, dict) and set(closure) == {*truth_host.END_FIELDS, 'packets'}
            and type(closure['packets']) is int and closure['packets'] == len(saved['packets'])
            and trclose_host.valid_fields({k: closure[k] for k in truth_host.END_FIELDS})
            and all(type(saved.get(k)) is int and saved[k] == closure[k] for k in truth_host.END_FIELDS),
            'cierre BND distinto de TR1END')
    ph = row.get('ph')
    require(isinstance(ph, list) and len(ph) in (0, SLOTS)
            and closure['count'] == (truth_host.PAIRS if ph else 0)
            and closure['packets'] == (truth_host.GROUPS * len(truth_host.VERSIONS) if ph else 0),
            'barrido BND incoherente')
    if ph:
        require(fields['begin'] == fields['finish'] in MASKS and fields['ready'] == 1,
                'reserva BND incompleta o distinta al cierre')
    else:
        require(not any(fields.values()), 'indicadores BND sin barrido')


def validate(row, index):
    """Mantiene todas las comprobaciones de TRUTH incluso sin adquisicion."""
    stats = truth_host.validate(row, index)
    audit_boundary(row)
    return stats


def check_image(digest):
    """Compara el candidato o el archivo guardado con la imagen local."""
    require(type(digest) is str and digest.lower() == hashlib.sha256(IMAGE.read_bytes()).hexdigest(),
            'SHA256 de BOUNDARY incorrecto')


def report(path):
    """Separa la integridad por reinicio del limite de tiempo y del contraste de signos."""
    path = Path(path)
    data = json.loads(path.read_text(encoding='utf8'), object_pairs_hook=balance_metrics.unique_fields)
    require(isinstance(data, dict), 'archivo BOUNDARY incorrecto')
    check_image(data.get('sha256'))
    order, rows = data.get('order'), data.get('sessions')
    require(order in (CHECK_ORDER, ORDER) and OUTPUTS.get(path.name.lower(), order) == order
            and isinstance(rows, list) and len(rows) <= len(order), 'serie BOUNDARY incorrecta')
    total, ticks = Counter(), []
    valid = peak = 0
    for index in range(len(order)):
        try:
            require(index < len(rows), 'sin iniciar')
            row = rows[index]
            coverage, times = balance_metrics.validate(row, index)
            costs = truth_host.audit_truth(row)
            audit_boundary(row)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError, ArithmeticError):
            # El informe nunca reproduce texto libre procedente del registro.
            print('sesion', index + 1, 'FAIL', 'sin iniciar' if index >= len(rows) else 'registro invalido')
            continue
        valid += 1
        print('sesion', index + 1, dict(coverage), dict(costs), row['boundary'], balance_metrics.timing(times))
        peak = max(peak, costs.pop('tr1_peak'))
        total.update(coverage)
        total.update(costs)
        ticks.extend(times)
    total['tr1_peak'] = peak
    print('sesiones validadas', valid, '/', len(order), dict(total), balance_metrics.timing(ticks))
    return int(valid != len(order))


def main(args):
    """Acorta solo la secuencia de arranque del control y conserva el plan de validacion."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) != 3:
        sys.exit('boundary_host.py PORT boundary.bin {boundarycheck.json,boundary.json} | boundary_host.py OUT.json')
    order = OUTPUTS.get(Path(args[2]).name.lower())
    require(order is not None, 'salida esperada boundarycheck.json o boundary.json')
    check_image(hashlib.sha256(Path(args[1]).read_bytes()).hexdigest())
    # FOLLOW delega en fine_host.run. Los validadores usan el plan completo de TRUTH.
    with patch.object(fine_host, 'ORDER', order), patch.object(fine_host, 'INVERSE', INVERSE[:len(order)]):
        return follow_host.run(*args, BoundaryRecords, validate, report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
