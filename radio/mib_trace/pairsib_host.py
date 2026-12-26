# SPDX-License-Identifier: AGPL-3.0-or-later
"""Collect paired broadcast counters and audit the assigned windows offline."""
from collections import Counter
import json
from pathlib import Path
import sys

import fine_host
import phase_host
from margin_host import require

JOIN = {'i', 'mix', 'used', 'trust', 'accepted'}
RV = {0: 0, 2: 2, 4: 3, 6: 1}


def assignment(window, inv):
    """Complement the ABBA pattern by reset, never by observed successes."""
    return int(window % 4 in (1, 2)) ^ inv


class JoinRecords:
    """Consume JOIN before GRID and forward every other record unchanged."""
    def __init__(self, cd, row):
        self.cd = cd
        self.row = row
        row['join'] = []

    def __getattr__(self, name):
        return getattr(self.cd, name)

    def records(self, stream, start):
        for line in self.cd.records(stream, start):
            if line.startswith(b'JOIN '):
                require('grid' not in self.row and len(self.row['join']) < 96, 'unexpected JOIN')
                self.row['join'].append(self.cd.cb.decode_counters(line, 'JOIN', JOIN))
            else:
                yield line


def validate(row, index):
    """Check raw PH totals, planned assignments and the source of each sum."""
    mode = int(fine_host.ORDER[index])
    inv = int(fine_host.INVERSE[index])
    require(row['index'] == index + 1 and row['mode'] == mode
            and type(row['inv']) is int and row['inv'] == inv, 'wrong reset')
    phase_host.validate(row)
    ph, joins = row['ph'], row['join']
    require(len(ph) == len(joins) and len(ph) in (0, 96), 'incomplete PH or JOIN')
    for i, (p, j) in enumerate(zip(ph, joins)):
        require(set(j) == JOIN and all(type(v) is int for v in j.values())
                and j['i'] == i and all(j[k] in (0, 1) for k in JOIN - {'i'}),
                'invalid JOIN schema or order')
        require(j['mix'] == assignment(i // 2, inv), 'wrong assignment')
        phase = 2 * (mode - 2) + 4 * (i % 2)
        require(p['phase'] in (-1, phase), 'wrong window phase')
        valid = p['phase'] == phase and p['rv'] == RV[phase]
        require(not j['trust'] or (p['work'] and not p['veto']), 'invalid trust')
        require(j['accepted'] == (valid and p['crc'] and p['uper'] and j['trust']),
                'wrong acceptance')
        if j['used'] or j['accepted']:
            require(p['work'] and valid,
                    'invalid current source')
        if j['used']:
            require(i % 2 and j['mix'] and p['step'] == 2 and p['dt'] > 0,
                    'invalid sum position or interval')
            prev = ph[i - 1]
            require(joins[i - 1]['trust'] and prev['grant'] and not prev['crc']
                    and prev['phase'] == phase - 4 and prev['rv'] == RV[phase - 4],
                    'invalid previous source')


def summarize(joins, inv):
    """Count one outcome per assigned pair and include both edges of each run."""
    counts = Counter()
    bits = ''
    for window in range(48):
        arm = assignment(window, inv)
        pair = joins[2 * window:2 * window + 2]
        counts[arm, 'assigned'] += 1
        counts[arm, 'observed'] += len(pair) == 2
        counts[arm, 'hit'] += any(j['accepted'] for j in pair)
        for j in pair:
            counts['used'] += j['used']
            counts['combined'] += j['used'] and j['accepted']
            bits += str(j['accepted'])
    bits = bits.ljust(96, '0')
    counts['blocks'] = sum('1' in bits[i:i + 8] for i in range(0, 96, 8))
    counts['longest'] = max(map(len, bits.split('1')))
    return counts


def display(counts):
    """Combined acceptances describe observed outcomes only."""
    for arm in (0, 1):
        print('mix', arm, 'windows with acceptance', counts[arm, 'hit'], '/',
              counts[arm, 'assigned'], 'observed windows', counts[arm, 'observed'])
    print('used', counts['used'], 'accepted with sum', counts['combined'])


def report(path):
    """Keep failed and unstarted resets in the assigned denominators."""
    data = json.loads(Path(path).read_text())
    sessions = data['sessions']
    require(data['order'] == fine_host.ORDER and len(sessions) <= len(fine_host.ORDER),
            'invalid series')
    total = Counter()
    valid = 0
    for index, mode in enumerate(fine_host.ORDER):
        row = sessions[index] if index < len(sessions) else {'status': 'not started'}
        print('session', index + 1, 'mode', mode, row['status'])
        joins = []
        if row['status'] == 'complete':
            try:
                validate(row, index)
            except (KeyError, ValueError, TypeError) as exc:
                print('invalid', exc)
            else:
                valid += 1
                joins = row['join']
                print('PBCH confirmed', row['mib']['confirmed'], 'PH rows', len(joins),
                      'raw CRC', row['si']['si_crc'], 'raw UPER', row['full']['status0'],
                      'captures', row['si']['si_cap'], 'two steps', row['dual']['two'],
                      'measured intervals', row['dual']['count'])
        counts = summarize(joins, int(fine_host.INVERSE[index]))
        display(counts)
        print('longest scheduled gap', counts['longest'], 'blocks with acceptance',
              counts['blocks'], '/ 12')
        total.update(counts)
    print('validated records', valid, '/', len(fine_host.ORDER))
    display(total)
    return int(valid != len(fine_host.ORDER))


def run(port, image, out):
    """Retain the original reset, command, persistence and error handling."""
    session, original_report = phase_host.session, phase_host.report

    def collect(stream, row, cd):
        session(stream, row, JoinRecords(cd, row))
        validate(row, row['index'] - 1)

    phase_host.session, phase_host.report = collect, report
    try:
        return fine_host.run(port, image, out)
    finally:
        phase_host.session, phase_host.report = session, original_report


if __name__ == '__main__':
    if len(sys.argv) == 2:
        sys.exit(report(sys.argv[1]))
    if len(sys.argv) == 4:
        sys.exit(run(*sys.argv[1:]))
    sys.exit('pairsib_host.py PORT IMAGE OUT.json | pairsib_host.py OUT.json')

