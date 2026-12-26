# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara pilotos reservados y dispersion de la misma cola en EPOCH."""
from collections import Counter, defaultdict
from itertools import groupby, product
from pathlib import Path
from statistics import median
import hashlib
import importlib
import json
import sys

from probe_metrics import assess
from quality_metrics import require
from si_integrity import issues

DIMS = ('d0', 'd1', 't01', 't23', 't11', 'd11')
EFFECTS = (-1, -1, 1, 1, 1, -1)
READ = ('d0', 'd1', 't01', 't23', 'd11', 'f01', 'f23', 'abs_angle')
DIRECTIONS = (-1, -1, 1, 1, -1, 1, 1, -1)


def centers(items):
    """Usar la mediana de diferencias para cada medida sobre una observacion comun."""
    return tuple(median(x) for x in zip(*items))


def gain(dif):
    """Un empate no prueba que la nueva prediccion sea mejor."""
    return tuple(x * d > 0 for x, d in zip(dif, EFFECTS))


def match(s, i):
    """A y B usan las mismas muestras. P y B difieren solo desde s11."""
    q, m, z = [s[k][i] for k in ('qual', 'smt', 'epoch')]
    start = q['n0'] + 80 * q['nr']
    count = z['tail16'] * 16
    total = q['n0'] + q['n1']
    require(count == 64 * q['nr'] > 0 and start + count == total, 'tail not covered')
    early = (q['d0'], q['d1'], q['t01'], z['t23a'], z['t11p'], z['d11p'])
    late = (m['d0'], m['d1'], m['t01'], z['t23b'], z['t11b'], z['d11b'])
    change = tuple(y - x for x, y in zip(early, late))
    actual = (late[:4] if z['b'] else early[:4]) + (
        z['d11b'] if z['b'] else z['d11a'], q['f01'], q['f23'], abs(q['angle']))
    return change, actual, (total, start, count), z['d11b'] - z['d11a']


def score(pairs):
    """Acierto frente a fallo en el mismo estrato. Medio punto por empate."""
    points = [0.] * len(READ)
    n = 0
    for miss, hit in pairs:
        for x, y in product(miss, hit):
            n += 1
            for k, (v, w) in enumerate(zip(x, y)):
                points[k] += ((w - v) * DIRECTIONS[k] > 0) + (w == v) / 2
    return n, points


def longest(flags):
    """La racha incluye el comienzo y el final del seguimiento."""
    return max((sum(1 for _ in g) for a, g in groupby(flags) if not a), default=0)


def state():
    """No mezclar los denominadores de adjudicaciones, lecturas y parejas."""
    return dict(arms=[Counter(), Counter()], votes=Counter(), geometry=Counter(),
                bands=defaultdict(Counter), subsets=defaultdict(list), all=[], tails=[],
                signs=Counter(), ranks=defaultdict(lambda: [[], []]),
                table=Counter(), intervals=Counter(), times=[], transport=Counter(),
                cal=Counter(), held=Counter(), probes=Counter(), complete=0)


def detail(s, ix, u, hold):
    """Separar oportunidades iniciales de lecturas que admiten combinacion."""
    a, b = Counter(), Counter()
    groups = (a, b)
    changes = []
    ph, joins = s['ph'], s['join']
    u['cal'].update(attempts=8, trusted=sum(j['trust'] for j in joins[:8]),
                    accepted=sum(j['accepted'] for j in joins[:8]))
    for i in range(8, len(ph)):
        q, z, p, j = [s[k][i] for k in ('qual', 'epoch', 'ph', 'join')]
        arm = z['b']
        target = groups[arm]
        target.update(cap=p['ok'], trusted=j['trust'], accepted=j['accepted'],
                      combined=j['used'], from_sum=j['used'] * j['accepted'])
        band = (s['mode'], arm, z['parity'], z['parity11'])
        if not i % 2:
            require(not j['used'] and s['epoch'][i+1]['b'] == arm, 'mixed decisions')
            for dest in (target, u['bands'][band]):
                dest.update(planned=1, first=j['accepted'], failed=j['trust']-j['accepted'],
                            absent=1-j['trust'], pair=int(bool(j['accepted'] or joins[i+1]['accepted'])))
        if not j['trust']:
            continue
        change, actual, geom, tail = match(s, i)
        u['geometry'][geom] += 1
        changes.append(change)
        u['tails'].append(tail)
        u['signs'][(int(change[4]>0)-int(change[4]<0),
                    int(change[5]>0)-int(change[5]<0))] += 1
        u['table'].update({k: z[k] for k in ('n4', 'n8', 'n23', 'n11', 'nheld11')})
        if not i % 2:
            key = (ix, arm, p['phase'], p['rv'], q['rb'], q['nr'], q['k'], q['cfi'])
            u['subsets'][arm, j['accepted']].append(actual)
            u['ranks'][key][j['accepted']].append(actual)
    dif = centers(changes)
    wins = gain(dif)
    vote = int(len(wins) == 6 and all(wins))
    u['votes'].update(quality=vote, pairs=int(b['pair'] > a['pair']),
                      first=int(b['first'] > a['first']),
                      refresh=int(len(wins) == 6 and all(wins[-2:])),
                      original=int(len(wins) == 6 and all(wins[:4])))
    u['all'].extend(changes)
    for arm in (0, 1):
        u['arms'][arm].update(groups[arm])
    mhz = s['grid']['mhz']
    steps = Counter(p['step'] if p['dt']>0 else -1 for p in ph[1:])
    u['intervals'].update(steps)
    u['times'].extend(p['dt']/(mhz * 1000) for p in ph[1:])
    print('reset', ix+1, len(changes), dif, 'vote', vote,
          'first fail absent pair accepted', *[[x[k] for k in ('first', 'failed', 'absent',
              'pair', 'accepted')] for x in groups], 'steps', dict(steps),
          'worst us', round(s['dual']['worst']/mhz, 2))
    if hold:
        hits = [j['accepted'] for j in joins[8:]]
        spans = [sum(hits[i:i+8]) for i in range(0, len(hits), 8)]
        ok = sum(p['step']==2 and p['dt']>0 for p in ph[9:])
        gap = longest(hits)
        print('hold', ix+1, 'start', [p['step'] for p in ph[1:8]], 'transition',
              ph[8]['step'], 'intervals', ok, 'blocks', spans, 'longest', gap)
        u['held'].update(intervals=ok, blocks=sum(map(bool, spans)), passed=int(
            len(hits)==96 and ok==95 and gap<=8 and all(spans)))
        return b['cap']==96 and b['planned']==48 and not a['cap']
    return all(x['cap']==44 and x['planned']==22 for x in groups)



def audit(path, kind):
    """Reconstruir los controles, probar ambas rondas y decidir sobre lo planificado."""
    host = importlib.import_module(kind + '_host')
    host.configure()
    data = json.loads(Path(path).read_text(encoding='utf8'))
    rows = data['sessions']
    hold = host.SLOTS == 104
    expected = '2323' if hold else '23232323'
    trials = len(expected)
    total = trials * host.SLOTS
    require(data['order']==host.ORDER==expected and len(rows)<=trials, 'order')
    require(data['sha256'].lower()==hashlib.sha256(Path(kind+'.bin').read_bytes()).hexdigest(),
            'image')
    control = assess(path, host)
    clean = len(rows)==trials
    u = state()
    print('changes', *DIMS)
    for ix, s in enumerate(rows):
        if s['status'] != 'complete':
            print('missing', ix+1, s['status'])
            clean = False
            continue
        host.validate(s, ix)
        trans = s['transport']
        u['transport'].update(valid=len(trans['packets']), damaged=trans['damaged'],
            missing=sum(map(len, trans['missing'])), slots=trans['count'], errors=trans['err'])
        errors = issues(s)
        n = s['si']['si_attempts']
        if (errors or n!=host.SLOTS or s['batch']['fallback'] or
                len(s['ph'])!=host.SLOTS or any(not p['ok'] or not p['work'] for p in s['ph']) or
                sorted(r['sf'] for r in s['ruse']) != [5,6] or
                any(r['active']!=n or r['fail'] or r['shadow'] for r in s['ruse'])):
            print('incomplete', ix+1, errors, n)
            clean = False
        for p in s['probe']:
            if not p['ok'] or p['err'] or p['alt'] >= 250000:
                print('probe conflict', ix+1, p['sf'], p['phase'], p['alt'])
                clean = False
            u['probes'][p['sf'], p['phase']] += 1
        if not s['ph'] or not detail(s, ix, u, hold):
            clean = False
        u['complete'] += 1
    print('geometry', dict(u['geometry']), 'counts', dict(u['table']))
    print('transport', dict(u['transport']), 'calibration', dict(u['cal']))
    print('median B-A D11', median(u['tails']) if u['tails'] else None,
          'T11 x D11 signs', dict(u['signs']))
    for key, v in sorted(u['bands'].items()):
        print('mode arm p8 p11', *key, 'first fail absent hit pairs',
              *[v[k] for k in ('first', 'failed', 'absent', 'pair', 'planned')])
    print('first order', *READ)
    for arm, counts in enumerate(u['arms']):
        for hit in (1, 0):
            values = u['subsets'][arm, hit]
            print('first', arm, hit, len(values), centers(values))
        n, wins = score(pair for key, pair in u['ranks'].items() if key[1]==arm)
        print('matched', arm, n, wins)
        print('arm', arm, dict(counts))
    ticks = u['times']
    print('intervals', dict(u['intervals']), 'dt ms', min(ticks, default=None), max(ticks, default=None))
    dif = centers(u['all'])
    v = u['votes']
    print('overall', len(u['all']), dif, 'votes', dict(v))
    intact = (clean and control and u['complete']==trials and
              u['transport']==Counter(valid=total*2, slots=total) and
              u['probes']==Counter({(sf, p):trials for sf in (0,5) for p in (0,20)}))
    if hold:
        passed = intact and u['held']['passed']==4
        print('hold', dict(u['held']), 'intact', intact, 'confirmed', passed)
    else:
        a, b = u['arms']
        balanced = (len(u['bands'])==16 and all(t['planned']==22 for t in u['bands'].values()))
        sufficient = (len(dif)==6 and all(gain(dif)[-2:]) and v['quality']>=5)
        passed = (intact and balanced and sufficient and u['intervals']==Counter({2:760})
                  and v['pairs']>=5 and b['pair']-a['pair']>=18)
        print('clean', clean, 'controls', control, 'intact', intact, 'balance', balanced,
              'quality', sufficient, 'pair gain', b['pair']-a['pair'], 'selected', passed)
    return passed


if __name__ == '__main__':
    path = Path(sys.argv[1])
    sys.exit(0 if audit(path, sys.argv[2] if len(sys.argv)>2 else path.stem) else 2)
