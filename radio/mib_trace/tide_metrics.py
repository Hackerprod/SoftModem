# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reproduce el contraste de COAST en una cohorte TIDE separada y sin abrir el puerto."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path
import sys
from typing import NamedTuple

import coast_metrics as base
import coast_quality as quality
import coast_temporal as temporal
from confirmhold_metrics import result
from gain_quality import average, center, fmt, sign
from margin_host import require
import tide_scope as gate
from truth_metrics import ERRORS, LIMIT

ARMS = ('a', 'b')
FIELDS = tuple(k for k in quality.FIELDS if k != 'clip')


class Contrast(NamedTuple):
    """Cobertura antes y despues del cruce y medias con un voto por estrato comun."""
    strata: tuple
    counts: tuple
    delta: dict
    combinations: int
    score: dict


def contrast(first, second, arm, *, phases=False, separation=False):
    """Resta las medianas de cada estrato. Solo al cruzar fases se retiran fase y RV."""
    require(arm in ARMS and not (phases and separation), 'contraste TIDE incorrecto')
    groups = []
    for rows in (first, second):
        group = defaultdict(list)
        for r in rows:
            require(not r.position.identity and r.delta is not None and r.observation.same_geometry,
                    'lectura TIDE fuera del contraste')
            if separation:
                require(getattr(r.observation, arm).accepted == bool(groups),
                        'orden de agotamiento y acierto incorrecto')
            group[r.key[2:] if phases else r.key].append(getattr(r, arm))
        groups.append(group)
    a, b = groups
    common = sorted(a.keys() & b.keys())
    counts = tuple(sum(len(g[k]) for k in common) for g in groups)
    delta, scores = defaultdict(list), defaultdict(list)
    pairs = 0
    for key in common:
        left, right = a[key], b[key]
        if separation:
            pairs += len(left)*len(right)
        for field in FIELDS:
            x, y = ([r[field] for r in rows] for rows in (left, right))
            delta[field].append(center(y)-center(x))
            if separation:
                # En aciertos se espera mas coherencia y menos dispersion. El empate vale medio.
                sense = 1 if field.startswith('T') else -1
                scores[field].append(average(Fraction(1+sense*sign(hit, miss), 2)
                                             for miss, hit in product(x, y)))
    return Contrast((len(a), len(b), len(common)), counts,
                    {k: average(delta[k]) for k in FIELDS}, pairs,
                    {k: average(scores[k]) for k in FIELDS} if separation else {})


def show(label, c):
    """El numero de combinaciones no pondera las diferencias ni las puntuaciones."""
    print(label, 'estratos inicial final comunes', *c.strata, 'lecturas comunes', *c.counts,
          'cambio', *(fmt(v) for v in c.delta.values()))
    if c.score:
        print(label, 'combinaciones', c.combinations, 'separacion', *(fmt(v) for v in c.score.values()))


def classification(n, arm):
    """Las asignaciones de una sola ruta cuentan para clasificarla aunque no den calidad comun."""
    if not n['verificadas']:
        return 'sin verificar NA'
    if n['agotada_'+arm]:
        return 'con agotamiento'
    return 'sin agotamiento' if n[arm] else 'sin asignaciones NA'


def profile(s, arm):
    """Separa los aciertos y agotamientos por ruta sin imputar valores a las ausencias."""
    name = arm.upper()
    label = f'{s.name} {name}'
    n = base.tally(s.positions)
    print(label, classification(n, name), 'aciertos agotamientos ausentes',
          n[name], n['agotada_'+name], n['ausente_'+name], 'de', n['verificadas'],
          'pleno', ('si' if n[name] == base.COMPARISONS else 'no') if n['verificadas'] else 'NA')
    if s.reason is not None:
        return None
    misses, hits = [], []
    for r in s.readings:
        (hits if getattr(r.observation, arm).accepted else misses).append(r)
    c = contrast(misses, hits, arm, separation=True)
    show(label+' acierto-agotamiento', c)
    # El calendario mantiene incluso las ausencias y la calidad exige geometria comparable.
    early, late = sorted({p.phase for p in s.positions})
    groups = [[r for r in s.readings if r.position.phase == phase] for phase in (early, late)]
    counts = [base.tally(p for p in s.positions if p.phase == phase) for phase in (early, late)]
    print(label, 'aciertos por fase', *(f"F{f} {v[name]}/{v['verificadas']}"
                                       for f, v in zip((early, late), counts, strict=True)))
    show(f'{label} F{late}-F{early}', contrast(*groups, arm, phases=True))
    return c


def crosses(block):
    """Compara los mismos modos con inversion opuesta sin reordenar por sus resultados."""
    for first, second in ((0, 2), (1, 3)):
        a, b = block[first], block[second]
        label = f'{b.name} menos {a.name}'
        require(a.mode == b.mode and a.inv != b.inv, 'cruce entre reinicios incompatible')
        if a.reason is not None or b.reason is not None:
            print(label, 'NA por veto o ausencia')
            continue
        for arm in ARMS:
            for decision, title in ((None, 'todas'), (True, 'aciertos'), (False, 'agotamientos')):
                groups = [[r for r in s.readings if decision is None or
                           getattr(r.observation, arm).accepted == decision] for s in (a, b)]
                show(f'{label} {arm.upper()} {title}', contrast(*groups, arm))


def diagnostic(row):
    """Solo publica las categorias y los contadores validados. No vuelca texto libre."""
    if not isinstance(row, dict) or 'diagnostic' not in row:
        return
    try:
        gate.check_diagnostic(row)
    except ERRORS:
        print('Diagnostico de rechazo no verificable')
        return
    d = row['diagnostic']
    print('Rechazo del lector', d['kind'], *(f'{k} {d[k]}' for k in gate.NUMBERS))


def verdict(rows):
    """El signo repetido y la magnitud son decisiones separadas de la integridad."""
    direction, magnitude, balances = base.direction(rows)
    for key, values in balances.items():
        print('Saldos', key, values)
    print('Apoyo positivo negativo empates',
          *(sum(sign(x) == s for x in balances['reinicios']) for s in (1, -1, 0)),
          'minimo', base.MIN_COUNT)
    print('Direccion', result(direction != 0), {1: 'B-A positivo', -1: 'B-A negativo',
                                                 0: 'inconsistente'}[direction])
    print('Magnitud', result(magnitude), 'saldo absoluto', abs(base.tally(rows)['saldo']),
          'umbral', f'{base.MIN_MAGNITUDE}/{base.TOTAL}')


def summarize(label, sessions, pairs, profiles):
    """Pondera por reinicio comparable. Un veto no reemplaza una puntuacion con cero."""
    quality.describe(label, sessions, technical=False)
    temporal.temporal(label, pairs, len(sessions)*temporal.PLANNED)
    for arm in ARMS:
        eligible = [c for c in profiles[arm] if c is not None and c.strata[2]]
        print(label, arm.upper(), 'reinicios comparables', f'{len(eligible)}/{len(sessions)}',
              'combinaciones', sum(c.combinations for c in eligible),
              'separacion media', *(fmt(average(c.score[k] for c in eligible)) for k in FIELDS),
              'acierto-agotamiento medio', *(fmt(average(c.delta[k] for c in eligible)) for k in FIELDS))


def session(name, i, row, reason, coverage):
    """Conserva la clave del plan original para la decision y usa etiquetas propias de TIDE."""
    s = quality.analyze(gate.original(name), i, row, reason)._replace(name=f'{Path(name).stem}/S{i+1}')
    print('Reinicio', s.name, 'modo', s.mode, 'inv', s.inv, 'integridad', result(reason is None))
    if reason is None:
        coverage.update(gate.validate(row, i, name))
        pairs = temporal.match(s.positions, row)
    else:
        print(s.name, 'exclusion', reason)
        diagnostic(row)
        pairs = []
    quality.describe(s.name, [s], technical=False)
    temporal.temporal(s.name, pairs, temporal.PLANNED)
    return s, pairs


@gate.scope()
def report(path):
    """El segundo bloque evalua las dos series juntas y nunca suma los controles."""
    path = Path(path)
    joint, technical = path.name == gate.SERIES[1], path.name == gate.CONTROL
    if joint:
        names = gate.SERIES
        inputs, intact = gate.evaluate(path)
    else:
        names, inputs = (path.name,), (gate.read_series(path),)
        intact = not inputs[0][1]
    print('TIDE control tecnico fuera del contraste' if technical else 'TIDE control previo PASS y excluido')
    print('Reserva historica Y1', gate.HISTORY[96], 'prefijos de 96 y', gate.HISTORY[gate.SLOTS], 'de 104')
    print('Calidad B-A en geometria igual. Medianas y signos positivo/igual/negativo', *quality.FIELDS)
    print('T D L en unidades de 0.0001. L pondera por componentes antes del peso W. No mide EVM.')
    print('Diferencias de medianas por estrato comun y separacion de aciertos y agotamientos', *FIELDS)
    print('PH i e i +', temporal.GAP, 'por ruta. Matrices 11 10 01 00. dT11 y dL final menos inicial sin escala.')
    coverage = Counter()
    sessions, all_pairs = [], []
    profiles = defaultdict(list)
    for name, (data, invalid) in zip(names, inputs, strict=True):
        print('Archivo', name, 'imagen', data['sha256'])
        block, pairs = [], []
        current = defaultdict(list)
        for i in range(len(gate.OUTPUTS[name])):
            row = data['sessions'][i] if i < len(data['sessions']) else None
            s, matched = session(name, i, row, invalid.get(i), coverage)
            block.append(s)
            pairs.extend(matched)
            for arm in ARMS:
                current[arm].append(profile(s, arm))
        if not technical:
            crosses(block)
        if joint:
            summarize(Path(name).stem, block, pairs, current)
        sessions.extend(block)
        all_pairs.extend(pairs)
        for arm in ARMS:
            profiles[arm].extend(current[arm])
    summarize('Total', sessions, all_pairs, profiles)
    slots = [r for s in sessions for r in s.slots]
    for field, keys in (('mode', base.MODES), ('phase', base.PHASES), ('order', base.ORDERS)):
        for key in keys:
            quality.calendar(f'{field} {key}', [r for r in slots if getattr(r.position, field) == key])
    total = len(sessions)
    valid = sum(s.reason is None for s in sessions)
    n = total*gate.SLOTS
    expected = dict(Y1=2*n, C1=gate.COPIES*total, SF5=n, SF6=n, PROBE=gate.ROWS*total,
                    pares=gate.PAIRS*total, celdas=16*total)
    print('Cobertura validada', *(f'{k} {coverage[k]}/{v}' for k, v in expected.items()))
    intact = intact and valid == total and all(coverage[k] == v for k, v in expected.items())
    print('Integridad TIDE', result(intact), f'{valid}/{total}')
    print('96/286 ocasiones por reinicio admitido, paso de 120 ms. Sin dictamen de continuidad a 40 ms.',
          'Limite en ciclos', LIMIT)
    if technical:
        print('Control tecnico TIDE', result(intact))
    elif not joint:
        print('Bloque A', result(intact), 'B sigue previsto incluso con vetos en A')
    elif not intact:
        print('Direccion y magnitud sin evaluar por cobertura o integridad')
    else:
        verdict([r.position for r in slots])
    return intact


def self_test():
    """Ejecuta solo las pruebas de metricas TIDE en memoria y rechaza una bateria vacia."""
    import unittest
    import tide_metrics_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(tide_metrics_test)
    require(suite.countTestCases() > 0, 'sin pruebas de metricas TIDE')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


def main(args):
    """El codigo de salida indica integridad tecnica sin exigir una direccion favorable."""
    if len(args) != 1:
        print('tide_metrics.py --self-test |', ' | '.join(gate.OUTPUTS), file=sys.stderr)
        return 2
    try:
        ok = self_test() if args[0] == '--self-test' else report(args[0])
        return 0 if ok else 2
    except (OSError, *ERRORS):
        print('Auditoria TIDE FAIL. Registro, imagen o antecedentes no verificables.')
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
