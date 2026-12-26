# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara el beneficio de W con indicadores anteriores a la ponderacion."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, product

from gain_quality import average, center, fmt, sign
from margin_host import require
import twin_metrics as reader
from twin_sessions import strata
from twin_wire import SCALE


BENEFIT = {state: int(state[1]) - int(state[0]) for state in reader.CLASSES}
CLASSES = tuple(a + '_' + b for a, b in product(BENEFIT, repeat=2) if BENEFIT[a] > BENEFIT[b])
FIELDS = ('C', 'R', 'L', 'T11B')
BASES = ('L', 'T11B')
ALL = 'total'


def order(group, field, reverse):
    """Empareja sin decisiones. Al invertir se invierten tambien los empates por PH."""
    require(field in BASES, 'indicador de orden desconocido')
    factor = -1 if field == 'L' else 1
    rows = sorted(group, key=lambda x: (factor*x.values[field], x.i), reverse=reverse)
    return tuple(zip(rows[::2], rows[1::2])), (rows[-1].i,) if len(rows) % 2 else ()


def score(counts):
    """Medio punto por empate y ningun voto por indicador ausente."""
    n = counts.total() - counts[None]
    return Fraction(2*counts[1] + counts[0], 2*n) if n else None


@dataclass(frozen=True)
class Table:
    """Todas las parejas de un solo orden o todos los cruces dentro de un estrato."""
    classes: Counter
    votes: dict
    distances: tuple
    omitted: tuple


def compare(group, field=None, reverse=False):
    """Orienta cada cruce por B y separa acuerdos de ambos tipos y recuperaciones de U."""
    if field is None:
        pairs, omitted = combinations(group, 2), ()
    else:
        pairs, omitted = order(group, field, reverse)
    classes, votes, distances = Counter(), defaultdict(Counter), []
    for a, b in pairs:
        x, y = a.observation.outcome, b.observation.outcome
        if BENEFIT[x] == BENEFIT[y]:
            classes['igual'] += 1
            continue
        if BENEFIT[x] < BENEFIT[y]:
            a, b, x, y = b, a, y, x
        key = x + '_' + y
        classes[key] += 1
        if field is not None:
            distances.append(abs(Fraction(a.values[field]) - Fraction(b.values[field])) / SCALE)
        for k in FIELDS if field is None else ('C', 'R'):
            v, w = a.values[k], b.values[k]
            point = None if v is None or w is None else sign(v, w) * (1 if k == 'L' else -1)
            votes[ALL, k][point] += 1
            votes[key, k][point] += 1
    n = len(group)
    expected = n*(n-1)//2 if field is None else n//2
    different = sum(classes[k] for k in CLASSES)
    require(classes.total() == expected == different + classes['igual']
            and (field is None or different == len(distances)),
            'cruces de beneficio incompletos')
    return Table(classes, dict(votes), tuple(distances), omitted)


def summarize(groups, key, field):
    """La media de un estrato usa sus cruces definidos. Cada reinicio pesa lo mismo."""
    votes, scores = Counter(), []
    used = 0
    for tables in groups:
        local = []
        for t in tables:
            counts = t.votes.get((key, field), Counter())
            votes.update(counts)
            if (v := score(counts)) is not None:
                local.append(v)
        if local:
            used += len(local)
            scores.append(average(local))
    return votes, used, len(scores), average(scores)


def describe(name, groups, field):
    """Expone medidas brutas y ponderadas sin dar a una clase el peso de otra."""
    tables = [table for group in groups for table in group]
    counts = sum((t.classes for t in tables), Counter())
    different = counts.total() - counts['igual']
    print('beneficio', name, 'pares', counts.total(), 'B igual', counts['igual'], 'B distinto', different,
          *(f'{k} {counts[k]}' for k in CLASSES))
    if field is not None:
        distances = [d for t in tables for d in t.distances]
        print('beneficio', name, 'extremos', sum(len(t.omitted) for t in tables),
              'distancia mediana maxima', fmt(center(distances)), fmt(max(distances, default=None)))
    for key in (ALL, *CLASSES) if field is None else (ALL,):
        for k in FIELDS if field is None else ('C', 'R'):
            votes, used, n, mean = summarize(groups, key, k)
            require(votes.total() == (different if key == ALL else counts[key]),
                    'indicadores de beneficio incompletos')
            print('beneficio', name, key, k, 'favorable empate contrario indefinido',
                  *(votes[i] for i in (1, 0, -1, None)), 'bruta', fmt(score(votes)),
                  'estratos', f'{used}/{len(tables)}', 'reinicios', f'{n}/{len(groups)}',
                  'media_disponible', fmt(mean), 'media_completa', fmt(mean if n == len(groups) else None))


def report(sessions):
    """Reutiliza solo las lecturas principales ya admitidas. Conserva los vetos sin votos."""
    print('Beneficio exploratorio MIDPOINT. B es W menos U. Clases en orden de B decreciente.')
    print('Mayor B frente a menor B con C R T11B menores y L mayor. Medio punto por empate.')
    print('Distancias en escala 0 a 1. Invertir incluye los empates y reutiliza observaciones.')
    groups = []
    for s in sessions:
        require(s.reason is None or not s.readings, 'beneficio fuera de admision')
        groups.append(tuple(strata(s.readings).values()))
        print('beneficio', s.name, 'fiables', f'{len(s.readings)}/{reader.COMPARISONS}',
              'ausentes', reader.COMPARISONS-len(s.readings) if s.reason is None else 'N/D',
              'veto', s.reason or 'ninguno')
    for field, reverse in ((None, False), *product(BASES, (False, True))):
        label = 'cruces' if field is None else field + ('_inverso' if reverse else '_directo')
        blocks = []
        for session, group in zip(sessions, groups, strict=True):
            tables = tuple(compare(g, field, reverse) for g in group)
            blocks.append(tables)
            if session.reason is None:
                name = session.name + '/' + label
                describe(name, [tables], field)
                if field is not None:
                    print('beneficio', name, 'PH aparte', tuple(i for t in tables for i in t.omitted))
        describe('ambos/' + label, blocks, field)
