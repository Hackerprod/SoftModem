# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge y audita los contadores de las cuatro sesiones HOLD."""
import json
from pathlib import Path
import sys

import anchor_host
import fine_host
import phase_host
from margin_host import require
from pairsib_host import JOIN, RV
from quality_host import QUAL, validate_quality

ORDER = '2323'
INVERSE = '0000'
CALIBRATION = anchor_host.CALIBRATION
SLOTS = CALIBRATION + 96
SCHEMAS = {'JOIN': JOIN, 'QUAL': QUAL, 'ANCH': anchor_host.ANCH}


def schedule(mode):
    """Mantiene la fase asignada durante la calibracion y la serie completa."""
    require(type(mode) is int and mode in (2, 3), 'invalid HOLD mode')
    return [mode - 2] * SLOTS


class HoldRecords:
    """Separa los tres grupos de contadores antes de GRID sin truncarlos."""

    def __init__(self, cd, row):
        self.cd = cd
        self.row = row
        for tag in SCHEMAS:
            row[tag.lower()] = []

    def __getattr__(self, name):
        return getattr(self.cd, name)

    def records(self, stream, start):
        """Deja los eventos y los demas contadores al lector de PH."""
        for line in self.cd.records(stream, start):
            for tag, keys in SCHEMAS.items():
                if line.startswith(tag.encode('ascii')):
                    group = self.row[tag.lower()]
                    require('grid' not in self.row and len(group) < SLOTS, 'unexpected ' + tag)
                    group.append(self.cd.cb.decode_counters(line, tag, keys))
                    break
            else:
                yield line


def validate_join(ph, joins, i, phase):
    """Verifica la decision estricta y las dos fuentes de una suma compatible."""
    p, j = ph[i], joins[i]
    require(isinstance(j, dict) and set(j) == JOIN and all(type(v) is int for v in j.values())
            and j['i'] == i and all(j[k] in (0, 1) for k in JOIN - {'i'}),
            f'invalid JOIN schema or order at {i}')
    require(j['mix'] == 1, f'wrong JOIN assignment at {i}')
    require(p['phase'] in (-1, phase), f'wrong window phase at {i}')
    valid = p['phase'] == phase and p['rv'] == RV[phase]
    require(not j['trust'] or (p['work'] and not p['veto']), f'invalid trust at {i}')
    require(j['accepted'] == (valid and p['crc'] and p['uper'] and j['trust']),
            f'wrong acceptance at {i}')
    if j['used'] or j['accepted']:
        require(p['work'] and valid, f'invalid current source at {i}')
    if j['used']:
        require(i % 2 and p['step'] == 2 and p['dt'] > 0, f'invalid sum interval at {i}')
        prev = ph[i - 1]
        require(joins[i - 1]['trust'] and prev['grant'] and not prev['crc']
                and prev['phase'] == phase - 4 and prev['rv'] == RV[phase - 4],
                f'invalid previous source at {i}')


def validate(row, index):
    """Comprueba todo el barrido y reconstruye la correccion solo con los pilotos iniciales."""
    require(type(index) is int and 0 <= index < len(ORDER)
            and type(row['index']) is int and row['index'] == index + 1
            and type(row['mode']) is int and row['mode'] == int(ORDER[index])
            and type(row['inv']) is int and row['inv'] == int(INVERSE[index]), 'wrong HOLD reset')
    ph = row['ph']
    # Sin adquisicion el receptor puede entregar un barrido vacio con sus totales.
    require(isinstance(ph, list) and len(ph) in (0, SLOTS), 'incomplete PH')
    for tag in SCHEMAS:
        group = row[tag.lower()]
        require(isinstance(group, list) and len(group) == len(ph), 'incomplete ' + tag)
    phase_host.validate(row)
    for i, p in enumerate(ph):
        phase = 2 * (row['mode'] - 2) + 4 * (i % 2)
        validate_join(ph, row['join'], i, phase)
        validate_quality(row['qual'][i], p)

    n, delta = anchor_host.estimate(row)
    for i, a in enumerate(row['anch']):
        require(isinstance(a, dict) and set(a) == anchor_host.ANCH
                and all(type(v) is int for v in a.values()) and a['i'] == i,
                f'invalid ANCH schema or order at {i}')
        if i < CALIBRATION:
            require(not any(a[k] for k in anchor_host.ANCH - {'i'}),
                    f'nonzero ANCH calibration at {i}')
        else:
            # B sigue asignada aunque falte la captura o la correccion sea cero.
            require(a['b'] == 1 and a['n'] == n and a['delta'] == a['hz'] == delta,
                    f'wrong frozen ANCH at {i}')


def configure():
    """Fija el orden de reinicio y el mismo limite para lectura y auditoria."""
    fine_host.ORDER = ORDER
    fine_host.INVERSE = INVERSE
    phase_host.schedule = schedule


def report(path):
    """Informa solo la integridad y conserva las sesiones fallidas en el total."""
    data = json.loads(Path(path).read_text(encoding='utf8'))
    sessions = data['sessions']
    require(data['order'] == ORDER and isinstance(sessions, list)
            and len(sessions) <= len(ORDER), 'invalid HOLD series')
    valid = 0
    for index, mode in enumerate(ORDER):
        row = sessions[index] if index < len(sessions) else {'status': 'not started'}
        print('session', index + 1, 'mode', mode, row['status'])
        if row['status'] != 'complete':
            continue
        try:
            validate(row, index)
        except (KeyError, TypeError, ValueError) as exc:
            print('invalid', exc)
        else:
            valid += 1
            print('PH JOIN QUAL ANCH rows per group', len(row['ph']), '/', SLOTS)
    print('validated records', valid, '/', len(ORDER))
    return int(valid != len(ORDER))


def run(port, image, out):
    """Conserva la persistencia original y no sustituye intentos fallidos."""
    session, original_report = phase_host.session, phase_host.report

    def collect(stream, row, cd):
        session(stream, row, HoldRecords(cd, row))
        validate(row, row['index'] - 1)

    phase_host.session, phase_host.report = collect, report
    try:
        return fine_host.run(port, image, out)
    finally:
        phase_host.session, phase_host.report = session, original_report


def main(args):
    """Comparte la configuracion entre el registro y la revision de un archivo."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return run(*args)
    sys.exit('hold_host.py PORT IMAGE OUT.json | hold_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
