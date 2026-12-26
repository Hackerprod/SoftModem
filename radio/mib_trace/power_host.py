# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge POWER y audita por separado el seguimiento y la ponderacion."""
from collections import Counter, deque
import json
from pathlib import Path
import sys

import anchor_host
import fine_host
import follow_host
import hold_host
import pairsib_host
import phase_host
import quality_host
from margin_host import require

ORDER = anchor_host.ORDER
INVERSE = anchor_host.INVERSE
SLOTS = anchor_host.SLOTS
CALIBRATION = anchor_host.CALIBRATION
PWR = {'i', 'b', 'applied', 'err', 'zero', 'clip', 'bits'}
SCHEMAS = {**hold_host.SCHEMAS, 'PWR': PWR}
GAP_FIELDS = {'zero': ('az', 'xz'), 'clip': ('ac', 'xc'), 'bits': ('ap', 'xp')}


class PowerRecords:
    """Separa los cuatro grupos antes de GRID con el limite del plan activo."""

    def __init__(self, cd, row):
        self.cd = cd
        self.row = row
        self.limit = len(phase_host.schedule(row['mode']))
        for tag in SCHEMAS:
            row[tag.lower()] = []

    def __getattr__(self, name):
        return getattr(self.cd, name)

    def records(self, stream, start):
        """Conserva los eventos del receptor y exige el esquema entero de cada grupo."""
        for line in self.cd.records(stream, start):
            for tag, keys in SCHEMAS.items():
                if line.startswith(tag.encode('ascii')):
                    group = self.row[tag.lower()]
                    require('grid' not in self.row and len(group) < self.limit, 'unexpected ' + tag)
                    group.append(self.cd.cb.decode_counters(line, tag, keys))
                    break
            else:
                yield line


def audit_tracking(row, index, plan):
    """Comprueba TRACKED con la longitud e inversiones del ensayo correspondiente."""
    require(type(index) is int and 0 <= index < len(plan.ORDER)
            and type(row['index']) is int and row['index'] == index + 1
            and type(row['mode']) is int and row['mode'] == int(plan.ORDER[index])
            and type(row['inv']) is int and row['inv'] == int(plan.INVERSE[index]),
            'wrong reset')
    ph = row['ph']
    require(isinstance(ph, list) and len(ph) in (0, plan.SLOTS), 'incomplete PH')
    for key in ('join', 'qual', 'anch'):
        require(isinstance(row[key], list) and len(row[key]) == len(ph), 'incomplete ' + key)
    phase_host.validate(row)
    for i, p in enumerate(ph):
        phase = 2 * (row['mode'] - 2) + 4 * (i % 2)
        hold_host.validate_join(ph, row['join'], i, phase)
        quality_host.validate_quality(row['qual'][i], p)
        a = row['anch'][i]
        require(isinstance(a, dict) and set(a) == anchor_host.ANCH
                and all(type(v) is int for v in a.values()) and a['i'] == i,
                f'invalid ANCH schema or order at {i}')
        if i < CALIBRATION:
            require(not any(a[k] for k in anchor_host.ANCH - {'i'}),
                    f'nonzero ANCH calibration at {i}')

    n, delta = anchor_host.estimate(row)
    hz = delta
    history = deque(maxlen=follow_host.WINDOW)
    stats = Counter(b_pairs=0, updates=0, retained=0, saturated=0)
    for i in range(min(CALIBRATION, len(ph))):
        history.append(follow_host.observation(row, i, 0))
    for start in range(CALIBRATION, len(ph), 2):
        # La primera pareja usa la calibracion y las demas usan las ocho posiciones previas.
        if start > CALIBRATION:
            hz, retained, saturated = follow_host.update(history, hz)
            stats['updates'] += 1
            stats['retained'] += retained
            stats['saturated'] += saturated
        for i in (start, start + 1):
            a = row['anch'][i]
            require(a['b'] == 1 and a['n'] == n and a['delta'] == delta,
                    f'wrong ANCH assignment or calibration at {i}')
            require(a['hz'] == hz, f'wrong ANCH Hz at {i}, expected {hz}')
        # Los huecos y las dos ramas de PWR ocupan su posicion en la misma ventana.
        history.extend(follow_host.observation(row, i, hz) for i in (start, start + 1))
        stats['b_pairs'] += 1
    return stats


def audit_power(row, continuous):
    """Contrasta cada PWR con PH y QUAL y comprueba los acumulados independientes GAP."""
    records = row['pwr']
    require(isinstance(records, list) and len(records) == len(row['ph']), 'incomplete PWR')
    totals = Counter(zero=0, clip=0, bits=0, applied=0)
    for i, z in enumerate(records):
        require(isinstance(z, dict) and set(z) == PWR and all(type(v) is int for v in z.values())
                and z['i'] == i, f'invalid PWR schema or order at {i}')
        b = 0
        if i >= CALIBRATION:
            pair = (i - CALIBRATION) // 2
            b = 1 if continuous else pairsib_host.assignment(pair, row['inv'])
        require(z['b'] == b, f'wrong PWR assignment at {i}')
        grant = row['ph'][i]['grant']
        q = row['qual'][i]
        # El receptor solo libera err cuando tambien termina la medicion de calidad.
        require(z['err'] == 0 and not q['invalid'], f'PWR or QUAL error at {i}')
        require(z['applied'] == b * grant, f'wrong PWR application at {i}')
        require(z['bits'] == q['n0'] + q['n1'] and (not grant or z['bits'] > 0),
                f'wrong PWR bit count at {i}')
        require(z['zero'] >= 0 and z['clip'] >= 0 and z['zero'] + z['clip'] <= z['bits'],
                f'invalid PWR counters at {i}')
        for key in totals:
            totals[key] += z[key]
    gap = row['gap']
    for key, fields in GAP_FIELDS.items():
        require(all(type(gap[k]) is int and gap[k] >= 0 for k in fields)
                and totals[key] == sum(gap[k] for k in fields), 'PWR GAP mismatch ' + key)
    return totals


def validate(row, index):
    """Exige seguimiento continuo y asignacion cruzada de la ponderacion."""
    stats = audit_tracking(row, index, anchor_host)
    stats.update(audit_power(row, continuous=False))
    return stats


def configure():
    """Usa el orden de POWER y conserva la fase del reinicio en ambas ramas."""
    fine_host.ORDER = ORDER
    fine_host.INVERSE = INVERSE
    phase_host.schedule = anchor_host.schedule


def report(path, plan=anchor_host, validator=validate):
    """Resume integridad y saturacion sin sustituir los reinicios fallidos."""
    data = json.loads(Path(path).read_text(encoding='utf8'))
    sessions = data['sessions']
    require(data['order'] == plan.ORDER and isinstance(sessions, list)
            and len(sessions) <= len(plan.ORDER), 'invalid series')
    total = Counter()
    valid = 0
    for index, mode in enumerate(plan.ORDER):
        row = sessions[index] if index < len(sessions) else {'status': 'not started'}
        print('session', index + 1, 'mode', mode, row['status'])
        if row['status'] != 'complete':
            continue
        try:
            stats = dict(validator(row, index))
            # b_pairs de TRACKED describe el seguimiento comun y no la ponderacion B.
            stats['tracked_pairs'] = stats.pop('b_pairs')
        except (KeyError, TypeError, ValueError) as exc:
            print('invalid', exc)
        else:
            valid += 1
            total.update(stats)
            print('PH JOIN QUAL ANCH PWR rows per group', len(row['ph']), '/', plan.SLOTS, stats)
    print('validated records', valid, '/', len(plan.ORDER), 'tracking and quantization', dict(total))
    return int(valid != len(plan.ORDER))


def main(args):
    """Comparte la validacion entre el registro y la auditoria offline."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, PowerRecords, validate, report)
    sys.exit('power_host.py PORT IMAGE OUT.json | power_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
