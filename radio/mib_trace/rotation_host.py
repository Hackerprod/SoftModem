# SPDX-License-Identifier: AGPL-3.0-or-later
"""Collect and audit paired or rotation-only broadcast counters."""
from collections import Counter
import json
from pathlib import Path
import re
import sys

import phase_host
from margin_host import require

ROT = set('i ready angle coh err crc uper trust same'.split())
FLAGS = ROT - {'i', 'angle', 'coh'}
RV = {0: 0, 2: 2, 4: 3, 6: 1}


class RotationRecords:
    """Keep ROT inside the current reset and preserve the PH protocol."""
    def __init__(self, cd, row):
        self.cd = cd
        self.row = row
        row['rot'] = []

    def __getattr__(self, name):
        return getattr(self.cd, name)

    def records(self, stream, start):
        limit = len(phase_host.schedule(self.row['mode']))
        for line in self.cd.records(stream, start):
            if line.startswith(b'ROT '):
                require('grid' not in self.row and len(self.row['rot']) < limit,
                        'unexpected ROT')
                self.row['rot'].append(self.cd.cb.decode_counters(line, 'ROT', ROT))
            else:
                yield line


def validate(row):
    """Require one ordered ROT record per PH, even for failed captures."""
    phase_host.validate(row)
    require(len(row['ph']) == len(row['rot']), 'unmatched PH and ROT')
    for i, (p, r) in enumerate(zip(row['ph'], row['rot'])):
        require(set(r) == ROT and all(type(v) is int for v in r.values())
                and r['i'] == i and all(r[k] in (0, 1) for k in FLAGS),
                'invalid ROT schema or order')
        require(0 <= r['coh'] <= 1000 and abs(r['angle']) <= 3142, 'invalid ROT estimate')
        require(r['uper'] <= r['crc'] <= p['work'], 'invalid ROT decode')
        require(not r['trust'] or (p['work'] and not p['veto'] and not r['err']),
                'invalid ROT trust')
        if row['mode'] < 2:
            require(not r['same'] or (p['uper'] and r['uper']), 'invalid payload match')
        else:
            require(not r['same'] and p['crc'] == r['crc'] and p['uper'] == r['uper'],
                    'rotation-only PH mismatch')


def summarize(mode, ph, rot):
    """Keep missing slots as misses and never compare a corrected run to itself."""
    plan = phase_host.schedule(mode)
    counts = Counter()
    bits = ''
    for i, arm in enumerate(plan):
        counts['assigned'] += 1
        counts[arm, 'assigned'] += 1
        if i >= len(ph):
            bits += '0'
            continue
        p, r = ph[i], rot[i]
        counts['observed'] += 1
        counts['captured'] += p['ok']
        counts['work'] += p['work']
        counts['grant'] += p['grant']
        counts['grant_no_estimate'] += p['grant'] and not r['ready']
        counts['veto'] += p['veto']
        counts['unknown_phase'] += p['phase'] == -1
        counts['unknown_rv'] += p['rv'] == -1
        counts['wrong_rv'] += p['phase'] in RV and p['rv'] >= 0 and RV[p['phase']] != p['rv']
        for key in ('ready', 'err', 'crc', 'uper', 'trust'):
            counts[key] += r[key]
        corrected = r['ready'] and r['trust'] and r['uper']
        counts['corrected'] += corrected
        counts[arm, 'corrected'] += corrected
        bits += str(corrected)
        if mode < 2:
            control = p['uper'] and r['trust']
            counts['ph_crc'] += p['crc']
            counts['ph_uper'] += p['uper']
            counts['control'] += control
            counts[arm, 'control'] += control
            counts['payload_pairs'] += p['uper'] and r['uper']
            counts['different'] += p['uper'] and r['uper'] and not r['same']
            counts['both'] += control and corrected
            counts['ph_only'] += control and not corrected
            counts['rot_only'] += corrected and not control
            counts['neither'] += not (control or corrected)
    print('ROT longest miss run', max(map(len, bits.split('1'))),
          '8-slot blocks with hit', sum('1' in bits[i:i+8] for i in range(0, len(bits), 8)),
          '/', len(bits)//8)
    return counts


def display(counts, paired):
    """Separate raw decoder outputs from trusted outcomes."""
    c = counts
    print('observed', c['observed'], '/', c['assigned'], 'captured', c['captured'],
          'work', c['work'], 'grant', c['grant'], 'grant without estimate', c['grant_no_estimate'],
          'ready', c['ready'], 'trust', c['trust'], 'err', c['err'],
          'SF6 veto', c['veto'], 'unknown phase/RV', c['unknown_phase'], c['unknown_rv'],
          'RV mismatch', c['wrong_rv'])
    print('ROT CRC/UPER', c['crc'], c['uper'], 'trusted ready UPER', c['corrected'], '/', c['assigned'])
    if paired:
        print('PH CRC/UPER', c['ph_crc'], c['ph_uper'], 'trusted UPER', c['control'], '/', c['assigned'],
              'PH only/ROT only/both/neither', c['ph_only'], c['rot_only'], c['both'], c['neither'],
              'payload differences', c['different'], '/', c['payload_pairs'])
    for arm in (0, 1):
        if c[arm, 'assigned']:
            print('AB'[arm], 'PH', c[arm, 'control'] if paired else 'n/a',
                  'ROT', c[arm, 'corrected'], 'assigned', c[arm, 'assigned'])


def report(path):
    """Audit every assigned reset without reassigning missing data."""
    data = json.loads(Path(path).read_text())
    sessions, order = data['sessions'], data['order']
    require(re.fullmatch('[0-3]+', order) and len(sessions) <= len(order), 'invalid series')
    totals = {True: Counter(), False: Counter()}
    valid = acquired = 0
    for index, mode in enumerate(map(int, order)):
        row = sessions[index] if index < len(sessions) else {'status': 'not started'}
        print('session', index+1, 'mode', mode, row.get('status', 'unknown'))
        ph, rot = [], []
        if row.get('status') == 'complete':
            try:
                require(row['index'] == index+1 and row['mode'] == mode, 'wrong reset')
                validate(row)
                confirmed = row['mib']['confirmed']
                dual, mhz = row['dual'], row['grid']['mhz']
                times = [round(dual[k]/mhz, 3) for k in ('min', 'max')] if dual['count'] else []
                print('PBCH confirmed', confirmed, 'intervals', dual['count'], 'steps', dict(Counter(p['step'] for p in row['ph'][1:])),
                      'above 40 ms', dual['above'], 'min/max us', times,
                      'ready links', dual['ready'], 'worst margin us', round(dual['worst']/mhz, 3))
                acquired += int(confirmed > 0)
                valid += 1
                ph, rot = row['ph'], row['rot']
            except (ValueError, TypeError, KeyError) as exc:
                print('invalid', exc)
        counts = summarize(mode, ph, rot)
        display(counts, mode < 2)
        totals[mode < 2].update(counts)
    print('validated sessions', valid, '/', len(order), 'PBCH confirmed sessions', acquired,
          '/', len(order), 'unknown', len(order)-valid)
    for paired, counts in totals.items():
        if counts:
            print('paired totals' if paired else 'rotation-only totals')
            display(counts, paired)
    return int(valid != len(order))


def run(port, image, out, order):
    """Reuse the original reset sequence and persistence, restoring hooks on error."""
    require(re.fullmatch('[0-3]+', order), 'invalid rotation order')
    session, original_report = phase_host.session, phase_host.report

    def collect(stream, row, cd):
        session(stream, row, RotationRecords(cd, row))
        validate(row)

    phase_host.session, phase_host.report = collect, report
    try:
        return phase_host.run(port, image, out, order)
    finally:
        phase_host.session, phase_host.report = session, original_report


if __name__ == '__main__':
    if len(sys.argv) == 2:
        sys.exit(report(sys.argv[1]))
    if len(sys.argv) == 5:
        sys.exit(run(*sys.argv[1:]))
    sys.exit('rotation_host.py PORT IMAGE OUT.json ORDER | rotation_host.py OUT.json')
