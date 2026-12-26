# SPDX-License-Identifier: AGPL-3.0-or-later
"""Diagnostica dos cierres de TRUTH sin convertir los rechazos en mediciones."""
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

import balance_metrics
import fine_host
import phase_host
import truth_host
from margin_host import require

IMAGE_SHA256 = 'ad6ad37dc7116f6275f913879ab9f64a30f0f1066fc3b6cd97ddf1b5e2deb08c'
ORDER = truth_host.ORDER[:2]
INVERSE = truth_host.INVERSE[:2]
REJECTION = 'fallo interno o autoprueba TR1'
EXPECTED = dict(count=0, err=1, calls=0, cycles=0, peak=0, self=1, packets=0)


def valid_fields(fields):
    """Aplica los anchos de TR1END sin interpretar el resultado de la prueba."""
    return (isinstance(fields, dict) and set(fields) == set(truth_host.END_FIELDS)
            and all(type(v) is int and 0 <= v < 2**(64 if k == 'cycles' else 32)
                    for k, v in fields.items()))


class ClosureRecords(truth_host.TruthRecords):
    """Observa el cierre ya analizado sin leer ni modificar bytes del transporte."""

    def records(self, stream, start):
        """Deja que TRUTH emita la misma excepcion y restaura la clase al salir."""
        row = self.row

        class ObservedRounds(truth_host.Rounds):
            def finish(self, fields):
                if valid_fields(fields):
                    row['closure'] = dict(fields, packets=len(self.packets))
                return super().finish(fields)

        with patch.object(truth_host, 'Rounds', ObservedRounds):
            yield from super().records(stream, start)


def collect(stream, row, cd):
    """Procesa en memoria y separa los contadores incluso si llega un barrido valido."""
    current = dict(row, trace=[], ph=[])
    try:
        original_session(stream, current, ClosureRecords(cd, current))
        truth_host.validate(current, current['index'] - 1)
    finally:
        for key in ('check', 'plan', 'observer', 'closure', 'status'):
            if key in current:
                row[key] = current[key]


original_session = phase_host.session


def compatible(row, index):
    """Exige el rechazo original y el patron exacto en el reinicio asignado."""
    plan = dict(index=index + 1, mode=int(ORDER[index]), inv=int(INVERSE[index]), plan=2)
    observer = row.get('observer')
    closure = row.get('closure')
    return (all(type(row.get(k)) is int and row[k] == v for k, v in plan.items())
            and row.get('check') is True and row.get('status') == REJECTION
            and isinstance(observer, dict) and set(observer) == set(balance_metrics.OBSERVER)
            and all(type(v) is int and v == 0 for v in observer.values())
            and closure == EXPECTED and all(type(v) is int for v in closure.values()))


def report(path):
    """Informa los dos intentos sin sustituir datos ausentes ni validar recepcion."""
    data = json.loads(Path(path).read_text(encoding='utf8'),
                      object_pairs_hook=balance_metrics.unique_fields)
    require(isinstance(data, dict) and data.get('order') == ORDER
            and type(data.get('sha256')) is str and data['sha256'].lower() == IMAGE_SHA256
            and isinstance(data.get('sessions'), list) and len(data['sessions']) <= len(ORDER),
            'serie de diagnostico incorrecta')
    rows = data['sessions']
    matches = 0
    for index in range(len(ORDER)):
        row = rows[index] if index < len(rows) else {}
        require(isinstance(row, dict), 'reinicio incorrecto')
        ok = compatible(row, index)
        matches += ok
        closure = row.get('closure')
        if not (isinstance(closure, dict) and closure.keys() == EXPECTED.keys()
                and all(type(v) is int for v in closure.values())):
            closure = None
        print('reinicio', index + 1, row.get('status', 'sin iniciar'), closure, 'compatible', ok)
    print('cierres compatibles con el diagnostico', matches, '/', len(ORDER))
    return int(matches != len(ORDER))


def main(args):
    """Fija los dos primeros reinicios de TRUTH y conserva el protocolo de fase."""
    if len(args) == 1:
        return report(args[0])
    if len(args) != 3:
        sys.exit('trclose_host.py PORT truth.bin trclose.json | trclose_host.py trclose.json')
    require(hashlib.sha256(Path(args[1]).read_bytes()).hexdigest() == IMAGE_SHA256,
            'SHA256 de TRUTH incorrecto')
    truth_host.configure()
    with patch.object(fine_host, 'ORDER', ORDER), patch.object(fine_host, 'INVERSE', INVERSE), \
            patch.object(phase_host, 'session', collect), patch.object(phase_host, 'report', report):
        return fine_host.run(*args)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
