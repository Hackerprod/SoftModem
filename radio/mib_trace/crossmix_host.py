# SPDX-License-Identifier: AGPL-3.0-or-later
"""Collect or audit the eight crossover resets in a dedicated CLI process."""
import sys

import fine_host
import pairsib_host
import phase_host
from margin_host import require
from pairsib_host import JOIN, RV
from sustain_host import assignment


def schedule(mode):
    """Assign four blocks before acquisition, regardless of missing observations."""
    require(type(mode) is int and mode in (2, 3), 'unknown crossover mode')
    first = mode - 2
    return [arm for arm in (first, 1 - first, 1 - first, first) for _ in range(24)]


def validate(row, index):
    """Check raw PH totals, planned assignments and the source of each sum."""
    mode = int(fine_host.ORDER[index])
    inv = int(fine_host.INVERSE[index])
    require(row['index'] == index + 1 and row['mode'] == mode
            and type(row['inv']) is int and row['inv'] == inv, 'wrong reset')
    phase_host.validate(row)
    plan = schedule(mode)
    ph, joins = row['ph'], row['join']
    require(len(ph) == len(joins) and len(ph) in (0, 96), 'incomplete PH or JOIN')
    for i, (p, j) in enumerate(zip(ph, joins)):
        require(set(j) == JOIN and all(type(v) is int for v in j.values())
                and j['i'] == i and all(j[k] in (0, 1) for k in JOIN - {'i'}),
                'invalid JOIN schema or order')
        require(j['mix'] == assignment(i // 2, inv), 'wrong assignment')
        phase = 2 * plan[i] + 4 * (i % 2)
        require(p['phase'] in (-1, phase), 'wrong window phase')
        valid = p['phase'] == phase and p['rv'] == RV[phase]
        require(not j['trust'] or (p['work'] and not p['veto']), 'invalid trust')
        require(j['accepted'] == (valid and p['crc'] and p['uper'] and j['trust']),
                'wrong acceptance')
        if j['used'] or j['accepted']:
            require(p['work'] and valid, 'invalid current source')
        if j['used']:
            require(i % 2 and j['mix'] and p['step'] == 2 and p['dt'] > 0,
                    'invalid sum position or interval')
            prev = ph[i - 1]
            require(joins[i - 1]['trust'] and prev['grant'] and not prev['crc']
                    and prev['phase'] == phase - 4 and prev['rv'] == RV[phase - 4],
                    'invalid previous source')


def configure():
    """Bind both live and offline checks to the same predetermined order."""
    fine_host.ORDER = '23232323'
    fine_host.INVERSE = '00000000'
    phase_host.schedule = schedule
    pairsib_host.assignment = assignment
    pairsib_host.validate = validate


def main(args):
    """Use the original reset and persistence protocol with no retries."""
    configure()
    if len(args) == 1:
        return pairsib_host.report(args[0])
    if len(args) == 3:
        return pairsib_host.run(*args)
    sys.exit('crossmix_host.py PORT IMAGE OUT.json | crossmix_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
