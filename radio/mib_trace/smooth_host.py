# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge SMT y contrasta cada medicion de SI publica con TRACKED y GAP."""
from collections import Counter
import json
from pathlib import Path
import sys

import anchor_host
import follow_host
import hold_host
import phase_host
import power_host
from margin_host import require
from quality_host import GRID_PRBS

ORDER = anchor_host.ORDER
INVERSE = anchor_host.INVERSE
SLOTS = anchor_host.SLOTS
CALIBRATION = anchor_host.CALIBRATION
SMT = {'i', 'b', 'applied', 'err', 'n0', 'n1', 'd0', 'd1', 't01', 'interior', 'zero'}
SCHEMAS = {**hold_host.SCHEMAS, 'SMT': SMT}


class SmoothRecords:
    """Conserva una fila por posicion y grupo antes del resumen GRID."""

    def __init__(self, cd, row):
        self.cd = cd
        self.row = row
        self.limit = len(phase_host.schedule(row['mode']))
        for tag in SCHEMAS:
            row[tag.lower()] = []

    def __getattr__(self, name):
        return getattr(self.cd, name)

    def records(self, stream, start):
        """Entrega PH y los eventos al lector base sin ocultar errores de formato."""
        for line in self.cd.records(stream, start):
            for tag, keys in SCHEMAS.items():
                if line.startswith(tag.encode('ascii')):
                    group = self.row[tag.lower()]
                    require('grid' not in self.row and len(group) < self.limit, 'unexpected ' + tag)
                    group.append(self.cd.cb.decode_counters(line, tag, keys))
                    break
            else:
                yield line


def interior_count(rb, nr):
    """Cada puerto tiene dos pilotos por PRB y conserva ambos extremos a cada lado de DC."""
    dc = GRID_PRBS // 2
    left = max(0, min(rb + nr, dc) - rb)
    right = nr - left
    return 4 * sum(max(0, 2 * width - 2) for width in (left, right))


def audit_gap(gap, counts):
    """Distingue CRC positivo de agotado para evitar que dos errores se compensen."""
    require(isinstance(gap, dict) and all(type(v) is int and v >= 0 for v in gap.values()),
            'invalid GAP counters')
    require(gap['pre'] == gap['turbo'] == 0 and gap['g'] == counts['g']
            and gap['x'] == counts['x']
            and sum(gap[f'i{i}'] for i in range(1, 9)) == counts['a'], 'SMT GAP grants mismatch')
    for side in ('a', 'x'):
        require(gap[side + 'e'] == gap[side + 'p'] == counts[side + 'p'],
                'SMT GAP bits mismatch ' + side)
        require(gap[side + 'z'] == counts[side + 'z']
                and gap[side + 'z'] + gap[side + 'c'] <= gap[side + 'p'],
                'SMT GAP zero mismatch ' + side)
        require(not any(gap[side + key] for key in 'tsnbr'), 'incomplete GAP ' + side)


def audit_smooth(row, continuous):
    """Comprueba ambas mediciones aun si la rama elegida no supera el CRC."""
    records = row['smt']
    require(isinstance(records, list) and len(records) == len(row['ph']), 'incomplete SMT')
    totals = Counter(applied=0, interior=0, zero=0, bits=0)
    counts = Counter()
    for i, z in enumerate(records):
        require(isinstance(z, dict) and set(z) == SMT and z['i'] == i
                and all(type(v) is int and 0 <= v <= 65535 for v in z.values()),
                f'invalid SMT schema or order at {i}')
        b = 0
        if i >= CALIBRATION:
            # El patron depende de la pareja programada incluso si falta un grant.
            pair = (i - CALIBRATION) // 2
            b = 1 if continuous else int(pair % 4 in (1, 2)) ^ row['inv']
        require(z['b'] == b, f'wrong SMT assignment at {i}')
        p, j, q = row['ph'][i], row['join'][i], row['qual'][i]
        require(p['grant'] == j['trust'], f'PH JOIN grant mismatch at {i}')
        require(not z['err'] and not q['invalid'], f'SMT or QUAL error at {i}')
        if not p['grant']:
            require(not any(z[k] for k in SMT - {'i', 'b'}), f'SMT without grant at {i}')
            continue

        require(z['applied'] == b, f'wrong SMT application at {i}')
        require(z['n0'] == q['n0'] and z['n1'] == q['n1'], f'SMT QUAL counts mismatch at {i}')
        require(all(z[k] <= 10000 for k in ('d0', 'd1', 't01')), f'invalid SMT quality at {i}')
        require(z['interior'] == interior_count(q['rb'], q['nr']), f'wrong SMT interior at {i}')
        bits = z['n0'] + z['n1']
        require(z['zero'] <= bits, f'invalid SMT zero at {i}')
        # GAP se clasifica por el CRC bruto y no por la aceptacion estricta.
        side = 'a' if p['crc'] else 'x'
        counts['g'] += 1
        counts[side] += 1
        counts[side + 'p'] += bits
        counts[side + 'z'] += z['zero']
        totals.update(applied=z['applied'], interior=z['interior'], zero=z['zero'], bits=bits)
    audit_gap(row['gap'], counts)
    return totals


def validate(row, index):
    """Reconstruye el seguimiento comun y comprueba el cruce de las dos ramas."""
    stats = power_host.audit_tracking(row, index, anchor_host)
    stats.update(audit_smooth(row, continuous=False))
    return stats


def configure():
    """Recupera el calendario cruzado de ocho reinicios y sus inversiones."""
    power_host.configure()


def report(path, plan=anchor_host, validator=validate):
    """Separa la integridad del registro del exito y conserva todos los reinicios."""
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
            stats['tracked_pairs'] = stats.pop('b_pairs')
        except (KeyError, TypeError, ValueError) as exc:
            print('invalid', exc)
        else:
            valid += 1
            total.update(stats)
            print('PH JOIN QUAL ANCH SMT rows per group', len(row['ph']), '/', plan.SLOTS, stats)
    print('validated records', valid, '/', len(plan.ORDER), 'tracking and smoothing', dict(total))
    return int(valid != len(plan.ORDER))


def main(args):
    """Comparte el mismo validador entre la recogida y la auditoria de un archivo."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, SmoothRecords, validate, report)
    sys.exit('smooth_host.py PORT IMAGE OUT.json | smooth_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
