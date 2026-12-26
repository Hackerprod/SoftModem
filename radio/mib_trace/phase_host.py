# SPDX-License-Identifier: AGPL-3.0-or-later
"""Collect public broadcast counters or audit an existing phase series offline."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import time

from margin_host import require

FIELDS = set('i arm ok work step phase rv offset cp lock grant crc uper veto dt'.split())


def schedule(mode):
    """Define all denominators before boot, including any unobserved slots."""
    require(type(mode) is int and mode in range(5), 'unknown mode')
    if mode == 4:
        return [None] * 96
    if mode >= 2:
        return [mode - 2] * 96
    return [arm for arm in (mode, 1-mode, 1-mode, mode) for _ in range(8)]


def validate(row):
    """Rebuild timing and decode counts without requiring a positive decode."""
    rows, grid, dual, si, full = (row[k] for k in ('ph', 'grid', 'dual', 'si', 'full'))
    plan = schedule(row['mode'])
    require(row['check'] and row['plan'] == row['sched']['plan'] == 2
            and row['hyp']['mode'] == dual['pair'] == 0, 'mode mismatch')
    require(len(rows) == si['si_pairs'] <= len(plan) and grid['mhz'] > 0, 'invalid sweep')
    for i, r in enumerate(rows):
        require(set(r) == FIELDS and all(type(v) is int for v in r.values())
                and r['i'] == i and r['arm'] in (0, 1)
                and plan[i] in (None, r['arm']), 'invalid PH order or schema')
        require(0 <= r['uper'] <= r['crc'] <= r['grant'] <= r['work'] <= r['ok'] <= 1
                and r['lock'] in (0, 1) and r['veto'] in (0, 1), 'invalid PH flags')
        require(r['phase'] in (-1, 2*r['arm'], 2*r['arm']+4)
                and -1 <= r['rv'] <= 3, 'invalid phase or RV')
        require(r['step'] > 0 if i else r['step'] == 0, 'invalid step')
        pair = i and rows[i-1]['ok'] and r['ok']
        require(r['dt'] > 0 if pair else r['dt'] == 0, 'invalid interval')
    for flag, key in [('ok', 'si_cap'), ('work', 'si_attempts'), ('grant', 'grants'),
                      ('crc', 'si_crc')]:
        require(sum(r[flag] for r in rows) == si[key], 'SI mismatch ' + key)
    require(sum(r['uper'] for r in rows) == full['status0'], 'FULL mismatch')
    steps = [r['step'] for r in rows[1:]]
    intervals = [r['dt'] for r in rows if r['dt']]
    require(grid['links'] == len(steps) and grid['bad'] == 0
            and grid['skips'] == sum(steps)-len(steps), 'GRID mismatch')
    expected = dict(one=steps.count(1), two=steps.count(2), later=sum(v > 2 for v in steps),
                    count=len(intervals), total=sum(intervals), min=min(intervals, default=0),
                    max=max(intervals, default=0), above=sum(v > 40000*grid['mhz'] for v in intervals))
    for key, value in expected.items():
        require(dual[key] == value, 'DUAL mismatch ' + key)
    require(dual['jobs'] == dual['joins'] and 0 <= dual['ready'] <= len(steps)
            and dual['worst'] <= dual['best'], 'DUAL jobs or margin mismatch')


def session(s, row, cd):
    """Use the dual receiver protocol and its strict integer-only schemas."""
    cb = cd.cb
    schemas = {
        'GRID': cd.GRID, 'COST': cd.COST, 'FULL': cd.KEYS, 'SI': cb.SI_KEYS, 'MIB': cb.MIB,
        'DUAL': set('pair jobs joins busy stack one two later count above min max total ready worst best'.split()),
        'SCHED': set('plan cp pss crs probes wait project pairs diff errors valid'.split()),
        'BATCH': set('only old new ab ba d5 d6 err fallback pos'.split()),
        'GAP': cd.GAP_KEYS | set('i5 i6 i7 i8 cb cr cx ub ur'.split()),
        'HYP': {'mode','present','uncertain'} | {f'h{i}' for i in range(10)} | {f'inferred{i}' for i in range(4)},
        'MASK': {'confirmed'} | {f'm{i}_{j}' for i in range(2) for j in range(16)}
                | {f'{k}{i}{j}' for k in 'ab' for i in range(5) for j in range(4)}
    }
    time.sleep(.6)
    s.dtr = False
    s.rts = True
    time.sleep(.2)
    s.reset_input_buffer()
    s.rts = False
    start = time.monotonic()
    while time.monotonic()-start < 18:
        line = s.readline().strip()
        if line == b'CHECK ok=1' and time.monotonic()-start > .05:
            row['check'] = True
        if line.startswith(b'LAB '):
            row['lab'] = cb.decode_counters(line, 'LAB', {f't{k}' for k in range(11)})
        if re.fullmatch(rb'ERR init=-?\d+', line):
            raise RuntimeError(line.decode())
        if line == b'READY' and row.get('check'):
            break
    else:
        raise RuntimeError('boot failed')
    row['plan'] = 2
    s.write(f"phase{row['mode']} fast mib 2165000 6 AB\n".encode('ascii'))
    for line in cd.records(s, start):
        if line.startswith((b'ERR', b'Guru', b'assert', b'READY', b'ESP-ROM')):
            raise RuntimeError('receiver event')
        if line.startswith(b'TRACE '):
            row['trace'].append(cb.decode_counters(line, 'TRACE', cb.TRACE))
        if line.startswith(b'PH '):
            require('grid' not in row and len(row['ph']) < len(schedule(row['mode'])), 'unexpected PH')
            row['ph'].append(cb.decode_counters(line, 'PH', FIELDS))
        for tag, keys in schemas.items():
            if line.startswith(tag.encode()+b' '):
                require(tag.lower() not in row, 'duplicate ' + tag)
                row[tag.lower()] = cb.decode_counters(line, tag, keys)
                if tag == 'MIB':
                    require(all(k.lower() in row for k in schemas), 'missing counters')
                    validate(row)
                    row['status'] = 'complete'
                    return
    raise RuntimeError('no result')


def run(port, image, out, order):
    """Persist the assigned order and never retry or replace a failed reset."""
    import collect_dual as cd
    require(re.fullmatch('[0-4]+', order), 'invalid order')
    path = Path(out)
    data = dict(sha256=hashlib.sha256(Path(image).read_bytes()).hexdigest(), order=order, sessions=[])
    with path.open('x') as fp:
        json.dump(data, fp)
    with cd.serial.Serial(port, 115200, timeout=1) as s:
        for index, mode in enumerate(order, 1):
            row = dict(index=index, mode=int(mode), status='started', trace=[], ph=[])
            data['sessions'].append(row)
            path.write_text(json.dumps(data))
            start = time.monotonic()
            try:
                session(s, row, cd)
            except OSError:
                row['status'] = 'UART error'
            except (ValueError, RuntimeError, KeyError) as exc:
                row['status'] = str(exc)
            row['seconds'] = round(time.monotonic()-start, 2)
            path.write_text(json.dumps(data, indent=1))
            print(index, row['status'], flush=True)
    return report(path)


def summary(rows, plan):
    """Report observed successes over assigned slots, retaining missing slots."""
    for arm, label in [(0, 'A'), (1, 'B'), (None, 'unassigned')]:
        n = plan.count(arm)
        if not n:
            continue
        seen = [r for r in rows if r['arm'] == arm]
        counts = Counter()
        for r in seen:
            counts.update(r)
        print(label, 'UPER', str(counts['uper'])+'/'+str(n), 'observed', len(seen),
              'capture', counts['ok'], 'work', counts['work'], 'grant', counts['grant'],
              'CRC', counts['crc'])


def report(path):
    """Audit saved records independently of serial access and RF success."""
    data = json.loads(Path(path).read_text())
    sessions, order = data['sessions'], data['order']
    require(re.fullmatch('[0-4]+', order) and len(sessions) <= len(order), 'invalid order')
    complete = acquired = 0
    all_rows, all_plan = [], []
    for i, mode in enumerate(order):
        row = sessions[i] if i < len(sessions) else {'status': 'not started'}
        print('session', i+1, 'mode', mode, row['status'])
        plan, rows = schedule(int(mode)), []
        if row['status'] == 'complete':
            try:
                require(row['index'] == i+1 and row['mode'] == int(mode), 'wrong session order')
                validate(row)
                confirmed = row['mib']['confirmed']
            except (KeyError, TypeError, ValueError) as exc:
                print('invalid', exc)
            else:
                complete += 1
                acquired += int(confirmed > 0)
                print('PBCH confirmed', confirmed, 'SI scheduled', len(row['ph']))
                rows = row['ph']
        # Mode 4 has no fixed assignment. Never impute a missing arm.
        if mode == '4':
            plan[:len(rows)] = [r['arm'] for r in rows]
        summary(rows, plan)
        all_plan.extend(plan)
        all_rows.extend(rows)
    print('validated sessions', complete, '/', len(order), 'PBCH confirmed sessions',
          acquired, '/', len(order), 'unknown', len(order)-complete)
    summary(all_rows, all_plan)
    return int(complete != len(order))


if __name__ == '__main__':
    if len(sys.argv) == 2:
        sys.exit(report(sys.argv[1]))
    if len(sys.argv) == 5:
        sys.exit(run(*sys.argv[1:]))
    sys.exit('phase_host.py PORT IMAGE OUT.json ORDER | phase_host.py OUT.json')
