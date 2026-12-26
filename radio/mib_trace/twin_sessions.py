# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara los reinicios principales y las lecturas vecinas sin elegir una variante."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from pathlib import Path
import sys

from confirmhold_metrics import result
from gain_quality import ARMS, D, average, center, fmt, sign
from margin_host import require
from truth_metrics import ERRORS
from twin_host import SERIES
import twin_metrics as reader
from twin_quality import Reading, Session, analyze
from twin_wire import SCALE

INDICATORS = ('T01B', 'T23B', 'T11B', 'P11B', 'D0B', 'D1B', 'D11B', 'L', 'C', 'R')
BASES = ('fiables', 'previstas', 'comunes')
LABELS = ('favorable', 'contrario', 'empate', 'tasa_igual', 'indefinido')
MATCH = {'T11B': 'L', 'L': 'T11B'}
HALF = Fraction(1, 2)


def accepted(reading: Reading, arm):
    """La decision de una ruta no condiciona la elegibilidad de la otra."""
    require(arm in ARMS and not reading.observation.identity, 'ruta o identidad fuera del contraste')
    value = reading.observation.u if arm == 'U' else reading.observation.w
    require(type(value) is bool, 'decision ausente en lectura comparable')
    return value


def strata(readings):
    """La clave incluye fase, RV, geometria, K, CFI, paridad y orden de calculo."""
    groups = defaultdict(list)
    seen = set()
    for r in readings:
        require(len(r.key) == 8 and not r.observation.identity and r.i not in seen,
                'estrato, identidad o posicion repetida')
        groups[r.key].append(r)
        seen.add(r.i)
    return groups


def quality(rows):
    """Usa todas las asignaciones de la sesion o estrato sin estratificar por acierto."""
    return {k: center(r.values[k] for r in rows) for k in INDICATORS}


def rate(rows, arm):
    """Los ceros observados se distinguen del caso sin denominador."""
    return Fraction(sum(accepted(r, arm) for r in rows), len(rows)) if rows else None


def difference(a, b):
    """Todos los cambios se expresan como segundo reinicio menos primero."""
    return None if a is None or b is None else b-a


def changed(a, b):
    """Distingue las inversiones de orden de una ganancia o perdida de empate."""
    if a is None or b is None:
        return 'indefinido'
    if sign(a) == sign(b):
        return 'igual'
    return 'inversion' if a and b else 'cambio_de_empate'


def vote(k, delta, metric):
    """Un empate en tasa queda sin direccion. Un empate de indicador se cuenta aparte."""
    if delta is None or metric is None:
        return 'indefinido'
    if not delta:
        return 'tasa_igual'
    if not metric:
        return 'empate'
    correct = sign(delta) * sign(metric) * (-1 if k in D else 1)
    return 'favorable' if correct > 0 else 'contrario'


@dataclass(frozen=True)
class Contrast:
    """Conserva las tres diferencias de tasa y las medianas comunes sin imputacion."""
    rates: dict
    raw: dict
    shared: dict
    sizes: tuple
    missing: dict

    def votes(self, basis):
        """El denominador programado cambia la tasa, no las observaciones de calidad."""
        metrics = self.shared if basis == 'comunes' else self.raw
        return {k: vote(k, self.rates[basis], metrics[k]) for k in INDICATORS}


def contrast(a: Session, b: Session, arm):
    """Empareja solo los estratos comunes de dos reinicios del mismo bloque y modo."""
    left_block, _, first_name = a.name.rpartition('/')
    right_block, _, second_name = b.name.rpartition('/')
    require(a.reason is None and b.reason is None and a.mode == b.mode and a.inv != b.inv
            and left_block == right_block and left_block in {Path(name).stem for name in SERIES}
            and (first_name, second_name) in (('S1', 'S3'), ('S2', 'S4')),
            'cruce de sesiones no admisible')
    left, right = a.readings, b.readings
    first, second = quality(left), quality(right)
    raw = {k: difference(first[k], second[k]) for k in INDICATORS}
    ga, gb = strata(left), strata(right)
    common = sorted(ga.keys() & gb.keys())
    deltas = defaultdict(list)
    for key in common:
        x, y = ga[key], gb[key]
        deltas['rate'].append(rate(y, arm)-rate(x, arm))
        u, v = quality(x), quality(y)
        for k in INDICATORS:
            deltas[k].append(difference(u[k], v[k]))
    hits = sum(accepted(r, arm) for r in right) - sum(accepted(r, arm) for r in left)
    rates = dict(fiables=difference(rate(left, arm), rate(right, arm)),
                 previstas=Fraction(hits, reader.COMPARISONS), comunes=average(deltas['rate']))
    # No alterar el peso de los demas estratos cuando falta la mediana de uno de ellos.
    missing = {k: deltas[k].count(None) for k in INDICATORS}
    shared = {k: None if missing[k] else average(deltas[k]) for k in INDICATORS}
    return Contrast(rates, raw, shared, (len(ga), len(gb), len(common)), missing)


def pairs(group, field, reverse):
    """Ordena sin mirar decisiones. El sentido opuesto invierte tambien los empates de PH."""
    require(field in MATCH and all(r.values[field] is not None for r in group),
            'indicador de emparejamiento ausente o desconocido')
    factor = 1 if field in D else -1
    order = sorted(group, key=lambda r: (factor*r.values[field], r.i))
    if reverse:
        order.reverse()
    return tuple(zip(order[::2], order[1::2])), order[-1].i if len(order) % 2 else None


@dataclass(frozen=True)
class Neighbors:
    """Las distancias corresponden solo a parejas con una aceptacion y un fallo."""
    counts: Counter
    distances: tuple
    score: Fraction | None
    omitted: tuple


def neighbors(session: Session, arm, field, reverse):
    """Cada lectura pertenece a lo sumo a una pareja por metodo, indicador y sentido."""
    require(session.reason is None and field in MATCH, 'sesion o indicador de vecinos no admisible')
    other = MATCH[field]
    counts = Counter()
    distances, scores, omitted = [], [], []
    for group in strata(session.readings).values():
        disjoint, last = pairs(group, field, reverse)
        counts['estratos'] += 1
        if last is not None:
            omitted.append(last)
        points = []
        for a, b in disjoint:
            x, y = accepted(a, arm), accepted(b, arm)
            if x == y:
                counts['ambos' if x else 'ninguno'] += 1
                continue
            hit, miss = (a, b) if x else (b, a)
            distances.append(abs(Fraction(a.values[field])-Fraction(b.values[field])) / SCALE)
            diff = difference(miss.values[other], hit.values[other])
            if diff is None:
                counts['indefinido'] += 1
                continue
            s = sign(diff) * (-1 if other in D else 1)
            counts[{-1: 'contrario', 0: 'empate', 1: 'favorable'}[s]] += 1
            points.append(Fraction(1+s, 2))
        if points:
            scores.append(average(points))
    counts.update(extremos=len(omitted), mixtas=len(distances), comparables=len(scores))
    require(2*(counts['ambos'] + counts['ninguno'] + counts['mixtas']) + counts['extremos']
            == len(session.readings), 'lecturas vecinas sin contabilizar')
    require(sum(counts[k] for k in ('favorable', 'empate', 'contrario', 'indefinido')) == len(distances),
            'parejas mixtas sin contabilizar')
    return Neighbors(counts, tuple(distances), average(scores), tuple(omitted))


def neighbor_summary(samples):
    """Media por reinicio comparable y fraccion bruta con medio punto por empate."""
    counts = Counter()
    distances, scores = [], []
    for sample in samples:
        counts.update(sample.counts)
        distances.extend(sample.distances)
        if sample.score is not None:
            scores.append(sample.score)
    votes = counts['mixtas']-counts['indefinido']
    points = counts['favorable'] + HALF*counts['empate']
    counts.update(mayor=sum(v > HALF for v in scores), igual=scores.count(HALF),
                  menor=sum(v < HALF for v in scores), reinicios=len(scores))
    return counts, points, votes, average(scores), center(distances), max(distances, default=None)



def describe_session(s):
    """Expone las dos coberturas y los valores indefinidos antes de comparar reinicios."""
    if s.reason is not None:
        print(s.name, 'veto', s.reason, 'sin verificar', reader.COMPARISONS)
        return
    rows = s.readings
    measured = len(rows)
    print(s.name, 'modo', s.mode, 'inv', s.inv, 'fiables', f'{measured}/{reader.COMPARISONS}',
          'sin asignacion', reader.COMPARISONS-measured, 'identidades excluidas',
          f'{len(s.controls)}/{reader.IDENTITIES}')
    for arm in ARMS:
        hits = sum(accepted(r, arm) for r in rows)
        print(s.name, arm, 'aciertos sobre fiables', f'{hits}/{measured}', fmt(rate(rows, arm)),
              'sobre previstas', f'{hits}/{reader.COMPARISONS}', fmt(Fraction(hits, reader.COMPARISONS)),
              'fallos con asignacion', measured-hits, 'sin fallos', measured > 0 and measured == hits,
              '80 aceptaciones', hits == reader.COMPARISONS)
    missing = Counter(k for r in rows for k in INDICATORS if r.values[k] is None)
    print(s.name, 'medianas', *(fmt(v) for v in quality(rows).values()), 'indefinidas', dict(missing))


def describe_contrasts(blocks, arm):
    """Los empates en tasa no se redistribuyen entre los indicadores favorables."""
    totals = defaultdict(Counter)
    complete = 0
    for block in blocks:
        for first, second in ((0, 2), (1, 3)):
            a, b = block[first], block[second]
            if a.reason is not None or b.reason is not None:
                print(arm, 'cruce omitido', a.name, a.reason or 'admitido', b.name, b.reason or 'admitido')
                continue
            c = contrast(a, b, arm)
            complete += 1
            raw = c.rates['fiables']
            print(arm, b.name, 'menos', a.name, 'tasas fiables previstas comunes',
                  *(fmt(c.rates[k]) for k in BASES), 'orden previstas', changed(raw, c.rates['previstas']),
                  'orden comunes', changed(raw, c.rates['comunes']), 'estratos A B comunes', *c.sizes)
            print(arm, b.name, 'diferencias medianas', *(fmt(v) for v in c.raw.values()))
            print(arm, b.name, 'diferencias por estratos', *(fmt(v) for v in c.shared.values()),
                  'estratos sin mediana', {k: v for k, v in c.missing.items() if v})
            print(arm, b.name, 'cambios de orden por indicador',
                  *(changed(c.raw[k], c.shared[k]) for k in INDICATORS))
            for basis in BASES:
                for k, label in c.votes(basis).items():
                    totals[basis, k][label] += 1
    print(arm, 'cruces completos', f'{complete}/4', 'conteos por indicador', *LABELS)
    for basis in BASES:
        for k in INDICATORS:
            values = totals[basis, k]
            require(sum(values.values()) == complete, 'cruces de sesiones incompletos')
            print(arm, basis, k, *(values[label] for label in LABELS))


def describe_neighbors(sessions, arm):
    """Informa los cuatro emparejamientos sin sumar entre tablas ni entre rutas."""
    for field, reverse in product(MATCH, (False, True)):
        first = 'peor' if reverse else 'mejor'
        start = f'{arm} vecinos por {field} desde {first}'
        samples = []
        for s in sessions:
            item = neighbors(s, arm, field, reverse)
            samples.append(item)
            print(start, s.name, 'estratos comparables', item.counts['comparables'],
                  'mixtas', item.counts['mixtas'], 'puntuacion', fmt(item.score), 'PH aparte', item.omitted)
        c, points, n, score, middle, maximum = neighbor_summary(samples)
        print(start, 'total', 'extremos', c['extremos'], 'ambos', c['ambos'], 'ninguno', c['ninguno'],
              'mixtas', c['mixtas'], 'otro', MATCH[field], 'puntos', fmt(points), 'de', n,
              'fraccion', fmt(points/n if n else None), 'favorables empates contrarios indefinidos',
              *(c[k] for k in ('favorable', 'empate', 'contrario', 'indefinido')))
        print(start, 'media por reinicio', fmt(score), 'comparables', f"{c['reinicios']}/{reader.RESETS}",
              'mayor igual menor que 0.5', c['mayor'], c['igual'], c['menor'],
              'distancia mediana maxima', fmt(middle), fmt(maximum))


def report(path):
    """El control solo autoriza la lectura de A y B. Nunca sustituye una observacion."""
    path = Path(path)
    require(path.name == SERIES[1], 'se requiere twin_b.json junto a A y el control')
    blocks, intact = reader.evaluate(path)
    print('TWIN sesiones principales. Control tecnico previo excluido. Sin identidades.')
    print('Medianas y diferencias en orden', *INDICATORS)
    print('T, P11B, D, L y C en unidades de 0.0001. R sin escala. Distancias de vecinos en escala de 0 a 1.')
    print('Indefinidas fuera de cada mediana. Sin mediana en un estrato comun no se imputa su cambio.')
    samples = []
    for name, (data, invalid) in zip(SERIES, blocks, strict=True):
        print('Archivo', name, data['sha256'])
        block = []
        for i in range(len(data['order'])):
            row = data['sessions'][i] if i < len(data['sessions']) else None
            session = analyze(name, i, row, invalid.get(i))
            describe_session(session)
            if session.reason is not None and isinstance(row, dict):
                print(session.name, 'estado registrado', row.get('status'))
            block.append(session)
        samples.append(block)
    eligible = [s for block in samples for s in block if s.reason is None]
    require(intact == (len(eligible) == reader.RESETS), 'dictamen de integridad contradictorio')
    if not intact:
        print('Contraste completo sin evaluar. Descripcion de reinicios y cruces admitidos.')
    for arm in ARMS:
        hits = [sum(accepted(r, arm) for r in s.readings) for s in eligible]
        clean = sum(n == len(s.readings) > 0 for s, n in zip(eligible, hits, strict=True))
        print(arm, 'reinicios admitidos', len(eligible), 'sin fallos con asignacion', clean,
              'con 80 aceptaciones', hits.count(reader.COMPARISONS))
        describe_contrasts(samples, arm)
        describe_neighbors(eligible, arm)
    print('Las parejas no se reutilizan dentro de una tabla. Las ordenaciones comparten lecturas.')
    print('Sin inferencia de independencia, continuidad a 40 ms ni seleccion.')
    print('Integridad para sesiones TWIN', result(intact), f'{len(eligible)}/{reader.RESETS}')
    return intact


def self_test():
    """Los registros sinteticos y los perfiles de prueba no intervienen en los informes."""
    import unittest
    import twin_sessions_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(twin_sessions_test)
    require(suite.countTestCases() > 0, 'sin pruebas de sesiones TWIN')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('twin_sessions.py twin_b.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Sesiones TWIN FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
