# SPDX-License-Identifier: AGPL-3.0-or-later
"""Collect three normal fast sweeps or audit saved timing without opening UART."""
import hashlib
import json
from pathlib import Path
import re
import sys
import time

RESETS = 3
FIELDS = set('i ok work step rx proc gap dt slack fixed'.split())


def require(condition, message):
    """Keep checks enabled even under python -O."""
    if not condition:
        raise ValueError(message)


def validate(row):
    """Reconstruct every grid link and timestamp interval before filtering work."""
    rows, grid, dual, si = (row[k] for k in ('slack', 'grid', 'dual', 'si'))
    require(row['check'] and row['plan'] == row['sched']['plan'] == 2
            and row['hyp']['mode'] == dual['pair'] == 0, 'mode mismatch')
    require(len(rows) == si['si_pairs'] <= 12 and grid['mhz'] > 0, 'invalid sweep')
    links = rows[1:]
    intervals, eligible = [], []
    for i, r in enumerate(rows):
        require(set(r) == FIELDS and all(type(v) is int for v in r.values())
                and r['i'] == i and 0 <= r['work'] <= r['ok'] <= 1, 'invalid SLACK row')
        require(r['rx'] >= 0 and (r['ok'] or not r['rx']), 'invalid return time')
        if not i:
            require(not any(r[k] for k in ('step', 'proc', 'gap', 'dt', 'slack', 'fixed')),
                    'initial link must be empty')
            continue
        prev = rows[i-1]
        require(r['step'] > 0 and r['proc'] >= 0, 'invalid dispatch order')
        if not (prev['ok'] and r['ok']):
            require(r['dt'] == r['gap'] == 0, 'interval without timestamps')
            continue
        require(r['gap'] >= 0 and r['dt'] > 0
                and prev['rx'] + r['proc'] + r['gap'] == r['dt'], 'invalid interval closure')
        intervals.append(r['dt'])
        if prev['work']:
            eligible.append(dict(r, rx_prev=prev['rx']))
    require(sum(r['ok'] for r in rows) == si['si_cap']
            and sum(r['work'] for r in rows) == si['si_attempts'], 'SI mismatch')
    steps = [r['step'] for r in links]
    require(grid['links'] == len(links) and grid['bad'] == 0
            and grid['skips'] == sum(steps)-len(steps), 'GRID mismatch')
    fixed = [r['fixed'] for r in links]
    expected = dict(one=steps.count(1), two=steps.count(2), later=sum(v > 2 for v in steps),
                    count=len(intervals), total=sum(intervals), min=min(intervals, default=0),
                    max=max(intervals, default=0), above=sum(v > 40000*grid['mhz'] for v in intervals),
                    ready=sum(v >= 0 for v in fixed), worst=min(fixed, default=0), best=max(fixed, default=0))
    for key, value in expected.items():
        require(dual[key] == value, 'DUAL mismatch ' + key)
    return eligible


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
    s.write(b'fast mib 2165000 6 AB\n')
    for line in cd.records(s, start):
        if line.startswith((b'ERR', b'Guru', b'assert', b'READY', b'ESP-ROM')):
            raise RuntimeError('receiver event')
        if line.startswith(b'TRACE '):
            row['trace'].append(cb.decode_counters(line, 'TRACE', cb.TRACE))
        if line.startswith(b'SLACK '):
            require('grid' not in row and len(row['slack']) < 12, 'unexpected SLACK')
            row['slack'].append(cb.decode_counters(line, 'SLACK', FIELDS))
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


def run(port, image, out):
    """Keep every reset, including partial rows, without replacing failed attempts."""
    import collect_dual as cd
    path = Path(out)
    data = dict(sha256=hashlib.sha256(Path(image).read_bytes()).hexdigest(), sessions=[])
    with path.open('x') as fp:
        json.dump(data, fp)
    with cd.serial.Serial(port, 115200, timeout=1) as s:
        for index in range(1, RESETS+1):
            row = dict(index=index, status='started', trace=[], slack=[])
            data['sessions'].append(row)
            path.write_text(json.dumps(data))
            start = time.monotonic()
            try:
                session(s, row, cd)
            except OSError:
                row['status'] = 'UART error'
            except (ValueError, RuntimeError) as exc:
                row['status'] = str(exc)
            row['seconds'] = round(time.monotonic()-start, 2)
            path.write_text(json.dumps(data, indent=1))
            print(index, row['status'], flush=True)
    return report(path)


def report(path):
    """Print cycle statistics for adjacent captures with previous work finished."""
    sessions = json.loads(Path(path).read_text())['sessions']
    complete = 0
    for i, row in enumerate(sessions, 1):
        print('session', row['index'], row['status'])
        if row['status'] != 'complete':
            continue
        try:
            require(i == row['index'], 'wrong session order')
            links = validate(row)
        except (KeyError, TypeError, ValueError) as exc:
            print('invalid', exc)
            continue
        complete += 1
        si, d = row['si'], row['dual']
        print('slots', si['si_pairs'], 'no_capture', si['si_pairs']-si['si_cap'],
              'no_timestamp_pair', row['grid']['links']-d['count'],
              'previous_incomplete', d['count']-len(links), 'eligible', len(links))
        if not links:
            continue
        print('above40', sum(r['dt'] > 40000*row['grid']['mhz'] for r in links),
              'ready40', sum(r['fixed'] >= 0 for r in links), 'cycles min mean max')
        for key in ('rx_prev', 'proc', 'gap', 'dt', 'slack', 'fixed'):
            values = [r[key] for r in links]
            print(key, min(values), round(sum(values)/len(values), 2), max(values))
    print('validated sessions', complete, '/', RESETS)
    return int(complete != RESETS or len(sessions) != RESETS)


if __name__ == '__main__':
    if len(sys.argv) == 2:
        sys.exit(report(sys.argv[1]))
    if len(sys.argv) == 4:
        sys.exit(run(*sys.argv[1:]))
    sys.exit('margin_host.py PORT IMAGE OUT.json | margin_host.py OUT.json')
