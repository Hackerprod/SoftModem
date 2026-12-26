# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita la correccion causal en las parejas de difusion publica de FOLLOW."""
from collections import Counter, deque
import json
import math
from pathlib import Path
import sys

import anchor_host
import fine_host
import hold_host
import pairsib_host
import phase_host
import quality_host
from margin_host import require

ORDER = anchor_host.ORDER
INVERSE = anchor_host.INVERSE
SLOTS = anchor_host.SLOTS
CALIBRATION = anchor_host.CALIBRATION
WINDOW = 8
HALF_PERIOD_HZ = 1000
MIN_RESULTANT = 1e-9


def observation(row, i, hz):
    """Cada hueco ocupa su posicion aunque no aporte un angulo a la suma."""
    p, j, q = (row[key][i] for key in ('ph', 'join', 'qual'))
    phase = 2 * (row['mode'] - 2) + 4 * (i % 2)
    if (p['grant'] and j['trust'] and not q['invalid']
            and p['phase'] == phase and p['rv'] == pairsib_host.RV[phase]):
        return q['angle'] / 1000.0 + hz * math.pi / HALF_PERIOD_HZ
    return None


def update(history, previous):
    """Devuelve Hz y los indicadores de retencion y saturacion de una pareja B."""
    x = y = 0.0
    for angle in history:
        if angle is not None:
            x += math.cos(angle)
            y += math.sin(angle)
    if math.hypot(x, y) <= MIN_RESULTANT:
        return previous, True, False

    # La rama principal gana los empates. Ambas frecuencias estan en un semiperiodo.
    hz = math.atan2(y, x) * HALF_PERIOD_HZ / math.pi
    if hz - previous > HALF_PERIOD_HZ:
        hz -= 2 * HALF_PERIOD_HZ
    elif previous - hz > HALF_PERIOD_HZ:
        hz += 2 * HALF_PERIOD_HZ
    bounded = max(-HALF_PERIOD_HZ, min(hz, HALF_PERIOD_HZ))
    # Separar la fraccion evita redondear dos veces junto a un empate.
    fraction, whole = math.modf(bounded)
    rounded = int(whole) + (fraction >= 0.5) - (fraction <= -0.5)
    return rounded, False, hz != bounded


def audit(row, index, plan):
    """Verifica los cuatro grupos sin reescribir los Hz observados ni consultar el CRC para B."""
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
    anchors = row['anch']
    for i, p in enumerate(ph):
        phase = 2 * (row['mode'] - 2) + 4 * (i % 2)
        hold_host.validate_join(ph, row['join'], i, phase)
        quality_host.validate_quality(row['qual'][i], p)
        a = anchors[i]
        require(isinstance(a, dict) and set(a) == anchor_host.ANCH
                and all(type(v) is int for v in a.values()) and a['i'] == i,
                f'invalid ANCH schema or order at {i}')
        if i < CALIBRATION:
            require(not any(a[k] for k in anchor_host.ANCH - {'i'}),
                    f'nonzero ANCH calibration at {i}')

    n, delta = anchor_host.estimate(row)
    previous = delta
    history = deque((observation(row, i, 0) for i in range(len(ph[:CALIBRATION]))), WINDOW)
    stats = dict(b_pairs=0, updates=0, retained=0, saturated=0)
    for start in range(CALIBRATION, len(ph), 2):
        pair = (start - CALIBRATION) // 2
        b = 1 if plan is hold_host else int(pair % 4 in (1, 2)) ^ row['inv']
        if b and stats['b_pairs']:
            previous, retained, saturated = update(history, previous)
            stats['updates'] += 1
            stats['retained'] += retained
            stats['saturated'] += saturated
        expected = previous if b else delta
        for i in (start, start + 1):
            a = anchors[i]
            require(a['b'] == b and a['n'] == n and a['delta'] == delta,
                    f'wrong ANCH assignment or calibration at {i}')
            require(a['hz'] == expected, f'wrong ANCH Hz at {i}, expected {expected}')
        # Solo una pareja B ya comprobada puede alimentar la siguiente.
        if b:
            stats['b_pairs'] += 1
            history.extend(observation(row, i, expected) for i in (start, start + 1))
    return stats


def validate(row, index):
    """Compara A congelada con B movil en el orden de ANCHOR."""
    return audit(row, index, anchor_host)


def configure():
    """Fija las mismas fases e inversiones para la lectura y el archivo."""
    anchor_host.configure()
    pairsib_host.validate = validate


def report(path, plan=anchor_host, validator=validate):
    """Separa la integridad de los registros del exito de recepcion."""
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
            stats = validator(row, index)
        except (KeyError, TypeError, ValueError) as exc:
            print('invalid', exc)
        else:
            valid += 1
            total.update(stats)
            print('PH JOIN QUAL ANCH rows per group', len(row['ph']), '/', plan.SLOTS, stats)
    print('validated records', valid, '/', len(plan.ORDER), 'observed B pairs', dict(total))
    return int(valid != len(plan.ORDER))


def run(port, image, out, records, validator, reporter):
    """Reutiliza la persistencia sin reintentos y restaura los lectores al terminar."""
    session, original_report = phase_host.session, phase_host.report

    def collect(stream, row, cd):
        session(stream, row, records(cd, row))
        validator(row, row['index'] - 1)

    phase_host.session, phase_host.report = collect, reporter
    try:
        return fine_host.run(port, image, out)
    finally:
        phase_host.session, phase_host.report = session, original_report


def main(args):
    """Mantiene los dos modos de uso del recolector ANCHOR."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return run(*args, anchor_host.AnchorRecords, validate, report)
    sys.exit('follow_host.py PORT IMAGE OUT.json | follow_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
