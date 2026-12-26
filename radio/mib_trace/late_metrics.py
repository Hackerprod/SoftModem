# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrasta el canal inicial y el actualizado en la misma asignacion fisica."""
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from statistics import median
import hashlib
import importlib
import json
import sys

from anchor_metrics import series
from probe_metrics import assess
from quality_metrics import require
from si_integrity import issues
from smooth_metrics import paired
import smoothhold_metrics

KEYS = ('d0', 'd1', 't01', 't23', 'f01', 'f23')
DIRECTION = (-1, -1, 1, 1, 1, 1)


def midpoint(values):
    """Las observaciones faltantes no aportan ceros."""
    return [median(col) for col in zip(*values)] if values else []


def channels(row, i):
    """Solo T23 usa la paridad reservada. Los pilotos contiguos quedan crudos."""
    q, m, x = [row[name][i] for name in ('qual', 'smt', 'late')]
    require(row['join'][i]['trust'] and not q['invalid'] and not m['err']
            and not x['err'] and x['n23'] > 0, 'unusable measurement')
    return tuple(tuple(src[k] for k in KEYS[:3]) + (x[key], q['f01'], q['f23'])
                 for src, key in ((m, 't23a'), (x, 't23b')))


def differences(observations):
    """Cada fila conserva las dos estimaciones de sus propios simbolos."""
    return [tuple(y - x for x, y in zip(a[:4], b[:4])) for a, b in observations]


def directions(deltas):
    """El signo esperado queda fijado antes de medir."""
    return [d * v > 0 for d, v in zip(DIRECTION, deltas)]


def first_counts(row, warm=8):
    """Ordena aciertos y fallos sin adjudicar el efecto de combinar a una lectura."""
    groups = defaultdict(lambda: [[], []])
    for i in range(warm, len(row['ph']), 2):
        p, j, q = [row[key][i] for key in ('ph', 'join', 'qual')]
        require(not j['used'], 'used combination on first slot')
        if not j['trust']:
            continue
        arm = row['late'][i]['b']
        key = (arm, p['phase'], p['rv'], q['rb'], q['nr'], q['k'], q['cfi'])
        groups[key][j['accepted']].append(channels(row, i)[arm])
    out = {}
    for arm in (0, 1):
        scores = [0] * len(KEYS)
        totals = [[], []]
        pairs = 0
        for k, (miss, hit) in groups.items():
            if k[0] != arm:
                continue
            totals[0].extend(miss)
            totals[1].extend(hit)
            for x, y in product(miss, hit):
                pairs += 1
                for j, (a, b, sign) in enumerate(zip(x, y, DIRECTION)):
                    scores[j] += 2 * ((b-a)*sign > 0) + int(a == b)
        out[arm] = (totals, pairs, [s/2 for s in scores])
    return out


def summarize(rows, warm=8):
    """Aplica una sola votacion por reinicio en el contraste temporal."""
    all_obs = []
    first = defaultdict(list)
    counts = Counter()
    favorable = Counter()
    per_parity = defaultdict(list)
    table = []
    votes = []
    for row in rows:
        if row['status'] != 'complete' or not row.get('ph'):
            print('no measurement', row['index'])
            continue
        observations = []
        for i in range(warm, len(row['ph'])):
            if not row['join'][i]['trust']:
                continue
            pair = channels(row, i)
            observations.append(pair)
            per_parity[row['late'][i]['parity']].append(pair)
        if not observations:
            print('no trustworthy grants', row['index'])
            continue
        all_obs.extend(observations)
        delta = midpoint(differences(observations))
        votes.append(directions(delta))
        table.append((row['index'], len(observations), delta, all(votes[-1])))
        for arm, (both, n, scores) in first_counts(row, warm).items():
            for hit, group in enumerate(both):
                first[arm, hit].extend(group)
            counts[arm] += n
            for k, s in zip(KEYS, scores):
                favorable[arm, k] += s
            if both[0] or both[1]:
                print('first', row['index'], arm, 'hit miss', len(both[1]), len(both[0]),
                      'matched', n, 'weighted', scores)
    print('paired change per reset', *KEYS[:4])
    for line in table:
        print(*line)
    joint = sum(map(all, votes))
    changes = list(map(directions, differences(all_obs)))
    print('sessions improved', list(map(sum, zip(*votes))), 'joint', joint)
    print('grants', len(all_obs), 'paired medians', midpoint(differences(all_obs)),
          'improved', list(map(sum, zip(*changes))), 'joint', sum(map(all, changes)))
    for parity, obs in sorted(per_parity.items()):
        print('fit parity', parity, len(obs), midpoint(differences(obs)))
    print('order', *KEYS)
    for arm in (0, 1):
        print('same grants', arm, midpoint([p[arm] for p in all_obs]))
        for hit in (1, 0):
            obs = first[arm, hit]
            print('first arm hit', arm, hit, len(obs), midpoint(obs))
        print('comparison order', arm, counts[arm], [favorable[arm, k] for k in KEYS])
    return joint


def audit(path, kind):
    """La promocion exige controles limpios incluso en la fase diagnostica."""
    host = importlib.import_module(kind + '_host')
    image = kind + '.bin'
    host.configure()
    data = json.loads(Path(path).read_text())
    rows = data['sessions']
    require(hashlib.sha256(Path(image).read_bytes()).hexdigest() == data['sha256'].lower(), 'hash')
    require(data['order'] == host.ORDER and len(rows) <= len(host.ORDER), 'schedule')
    control = assess(path, host)
    complete = len(rows) == len(host.ORDER)
    steps = Counter()
    active = Counter()
    wins = 0
    hits = [0, 0]
    for ix, row in enumerate(rows):
        errors = issues(row)
        if errors:
            complete = False
            print('audit', ix+1, errors)
        if row['status'] != 'complete':
            continue
        host.validate(row, ix)
        n = row['si']['si_attempts']
        if (n != host.SLOTS or len(row['ph']) != host.SLOTS or row['batch']['fallback']
                or any(not p['ok'] for p in row['ph'])):
            complete = False
        for r in row['ruse']:
            if (r['active'] != n or r['calls'] != n or r['fail'] or r['shadow']
                    or any(r[k] for k in ('bins','diff','llr','bad'))
                    or any(r['want'+k] != r['used'+k] or not r['want'+k] for k in '23')):
                complete = False
            active[r['sf']] += r['active']
        local = [0, 0]
        for i in range(8, len(row['ph']), 2):
            arm = row['late'][i]['b']
            require(arm == row['late'][i+1]['b'], 'broken pair')
            local[arm] += int(any(j['accepted'] for j in row['join'][i:i+2]))
        for a, n in enumerate(local):
            hits[a] += n
        wins += int(local[1] > local[0])
        steps.update(p['step'] if p['dt'] > 0 else -1 for p in row['ph'][1:])
    print('raw to smoothed')
    if len(host.ORDER) == 8:
        decoding = series(path, image=image, host=host, treatment='late')
        paired(rows)
    else:
        decoding = smoothhold_metrics.evaluate(path, host, image)
    print('smoothed to refreshed')
    quality = summarize(rows)
    ok = decoding and control and complete
    if len(host.ORDER) == 8:
        ok = (ok and quality >= 5 and wins >= 5 and steps == Counter({2:760})
              and hits[1] - hits[0] >= 18)
    print('control', control, 'integrity', complete, 'active', dict(active), 'steps', dict(steps),
          'quality', quality, 'pair hits', hits, 'wins', wins, 'net', hits[1] - hits[0])
    print(kind, 'PASS' if ok else 'FAIL')
    return ok


if __name__ == '__main__':
    source = Path(sys.argv[1])
    sys.exit(0 if audit(source, sys.argv[2] if len(sys.argv) > 2 else source.stem) else 2)
