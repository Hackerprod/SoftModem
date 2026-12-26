# SPDX-License-Identifier: AGPL-3.0-or-later
"""Separar la contribucion de los puertos sin elegir a partir del mejor reinicio."""
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import hashlib
import importlib
import json
import sys

from late_metrics import midpoint
from probe_metrics import assess
from quality_metrics import require
from si_integrity import issues

NAMES = ('00', '10', '01', '11')
METRICS = ('d0', 'd1', 't01', 't23', 'f01', 'f23')


def measure(s, i):
    """D usa la ruta real. Las dos predicciones de pilotos se miden en cada mascara."""
    m, a, q = (s[key][i] for key in ('smt', 'port', 'qual'))
    require(s['join'][i]['trust'] and a['done'] and a['used'] == a['mask'], 'invalid selection')
    delta = (a['d0']-m['d0'], a['d1']-m['d1'], a['t01']-m['t01'], a['t23b']-a['t23a'])
    selected = (a['d0'], a['d1'], a['t01'] if a['mask'] & 1 else m['t01'],
                a['t23b'] if a['mask'] & 2 else a['t23a'], q['f01'], q['f23'])
    return delta, selected


def quality_vote(mask, changes):
    """El control 00 no es un candidato. Se aplican los criterios predefinidos."""
    if not changes or not mask:
        return False
    d0, d1, t01, t23 = changes
    if mask == 1:
        return d1 < 0 and t01 > 0
    if mask == 2:
        return d1 < 0 and t23 > 0
    return d0 < 0 and d1 < 0 and t01 > 0 and t23 > 0


def contrasts(h, n):
    """Los efectos de las primeras lecturas usan turnos distintos de la misma serie."""
    e = h[3]-h[1]-h[2]+h[0]
    return [(h[1]+h[3]-h[0]-h[2])/(2*n), (h[2]+h[3]-h[0]-h[1])/(2*n), e/n]


def collect(s, ix, aggregate):
    """No sustituir un turno sin asignacion por otro mejor."""
    seen = [Counter() for _ in NAMES]
    changes = [[] for _ in NAMES]
    for start in range(8, len(s['ph']), 2):
        z = s['port'][start]
        mask, parity = z['mask'], z['parity']
        require(mask == s['port'][start+1]['mask'], 'split pair')
        total = seen[mask]
        total['pairs'] += 1
        total['ok'] += int(any(j['accepted'] for j in s['join'][start:start+2]))
        band = (mask, s['mode'], parity)
        group = aggregate['band'][band]
        group['pairs'] += 1
        for i in (start, start+1):
            p, j, q = (s[key][i] for key in ('ph','join','qual'))
            total.update(cap=p['ok'], grants=j['trust'], valid=j['accepted'],
                         combined=j['used'], from_sum=j['used']*j['accepted'])
            if i == start:
                require(not j['used'], 'combined first')
                total.update(first=j['accepted'], measured=j['trust'])
                group.update(first=j['accepted'], measured=j['trust'])
            if not j['trust']:
                continue
            d, selected = measure(s, i)
            changes[mask].append(d)
            aggregate['changes'][mask].append(d)
            aggregate['part'][band].append(d)
            if i == start:
                key = (mask, ix, p['rv'], p['phase'], q['rb'], q['nr'], q['k'], q['cfi'])
                aggregate['rank'][key][j['accepted']].append(selected)
                aggregate['first'][mask,j['accepted']].append(selected)
    per = [midpoint(vals) for vals in changes]
    for mask, total in enumerate(seen):
        aggregate['totals'][mask].update(total)
        aggregate['quality'][mask] += int(quality_vote(mask, per[mask]))
        aggregate['wins'][mask] += int(total['first'] > seen[0]['first'])
    h = [t['first'] for t in seen]
    print('reset', ix+1, 'first', h, 'pairs', [t['ok'] for t in seen], 'valid',
          [t['valid'] for t in seen], 'interaction', round(contrasts(h, 11)[2], 4))
    print('paired', ix+1, [len(c) for c in changes], *per)
    return all(t['pairs'] == 11 for t in seen)


def rank(aggregate):
    """Medianas descriptivas y recuentos dentro de estratos con ambos desenlaces."""
    score = [[0]*len(METRICS) for _ in NAMES]
    n = Counter()
    for key, (miss, hit) in aggregate['rank'].items():
        mask = key[0]
        for a,b in product(miss, hit):
            n[mask] += 1
            for j, (x,y) in enumerate(zip(a,b)):
                score[mask][j] += int((x>y) if j<2 else (x<y)) + 0.5*(x==y)
    print('order', *METRICS)
    for mask, name in enumerate(NAMES):
        for hit in (1,0):
            v = aggregate['first'][mask,hit]
            print('first', name, hit, len(v), midpoint(v))
        print('strata', name, n[mask], score[mask])


def nominate(rows, host, control):
    """El diagnostico puede nominar un unico candidato para otra serie independiente."""
    a = dict(changes=defaultdict(list), part=defaultdict(list), first=defaultdict(list),
             rank=defaultdict(lambda:[[],[]]), band=defaultdict(Counter),
             totals=[Counter() for _ in NAMES], quality=Counter(), wins=Counter())
    complete = len(rows) == len(host.ORDER)
    steps, n = Counter(), Counter()
    for ix, s in enumerate(rows):
        if s.get('status') != 'complete':
            print('missing', ix+1, s.get('status'))
            complete = False
            continue
        host.validate(s,ix)
        errors = issues(s)
        if errors:
            print('issue', ix+1, errors)
            complete = False
        steps.update(p['step'] if p['dt'] > 0 else -1 for p in s['ph'][1:])
        n.update(cap=sum(p['ok'] for p in s['ph']), inspect=s['si']['si_attempts'],
                 all_grant=sum(j['trust'] for j in s['join']),
                 all_accept=sum(j['accepted'] for j in s['join']),
                 calibration=sum(j['accepted'] for j in s['join'][:8]),
                 calibration_grant=sum(j['trust'] for j in s['join'][:8]))
        if (s['batch']['fallback'] or s['si']['si_attempts'] != host.SLOTS
                or any(r['active'] != host.SLOTS or r['shadow'] or r['fail'] for r in s['ruse'])):
            complete = False
        if not collect(s,ix,a):
            complete = False
    print('coverage', dict(n), 'steps', dict(steps))
    rank(a)
    totals = a['totals']
    h = [t['first'] for t in totals]
    candidates = []
    for band, z in sorted(a['band'].items()):
        print('mode-parity', band, z['first'], z['measured'], z['pairs'], midpoint(a['part'][band]))
    for mask, t in enumerate(totals):
        quality, wins = a['quality'][mask], a['wins'][mask]
        v = a['changes'][mask]
        if mask in (0, 2):
            require(not any(d[0] for d in v), 'D0 control failure')
        if mask == 0:
            require(not any(d[1] for d in v), 'D1 control failure')
        print('arm', NAMES[mask], dict(t), 'paired', midpoint(v), 'Q', quality, 'W', wins)
        if (mask and quality >= 5 and wins >= 5 and h[mask] > h[0] and t['ok'] >= totals[0]['ok']
                and (mask != 3 or h[3] > max(h[1], h[2]))):
            candidates.append(mask)
    usable = (complete and control and steps == Counter({2:760}) and n['cap']==n['inspect']==768
              and all(t['pairs']==88 for t in totals))
    # Evitar que las oportunidades por medir del informe parcial parezcan fallos.
    if len(rows) == len(host.ORDER) and all(s.get('status') != 'started' for s in rows):
        n = min(t['pairs'] for t in totals)
        missing = 88 - n
        print('effects on scheduled denominator', contrasts(h, 88))
        if missing:
            # Extremos de los contrastes lineales sin imputar una lectura de radio.
            box = [contrasts([v+d for v,d in zip(h,ds)],88)
                   for ds in product((0,missing),repeat=4)]
            print('unknown first per arm', missing, 'possible ranges',
                  [(min(column),max(column)) for column in zip(*box)])
            if n:
                print('effects on complete records', contrasts(h, n))
    chosen = None
    if candidates and usable:
        chosen = 3 if 3 in candidates else max(candidates,key=lambda m:(h[m],-m))
    print('capture', complete, 'control', control, 'timing', steps == Counter({2:760}),
          'descriptive criteria only', candidates, 'nomination', NAMES[chosen] if chosen is not None else 'none',
          'promotion not evaluated')
    return chosen


def audit(path, kind):
    """El SHA y el calendario de ocho reinicios preceden al analisis de resultados."""
    host = importlib.import_module(kind + '_host')
    host.configure()
    data = json.loads(Path(path).read_text(encoding='utf8'))
    require(data['sha256'].lower()==hashlib.sha256(Path(kind+'.bin').read_bytes()).hexdigest(), 'hash')
    require(data['order']==host.ORDER=='23232323' and len(data['sessions'])<=8, 'schedule')
    return nominate(data['sessions'], host, assess(path,host))


if __name__ == '__main__':
    path = Path(sys.argv[1])
    selected = audit(path,sys.argv[2] if len(sys.argv)>2 else path.stem)
    sys.exit(0 if selected is not None else 2)
