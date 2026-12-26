# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita FOCAL sin abrir el puerto ni usar controles para decidir sobre la serie."""
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import sys
from typing import NamedTuple

import coast_metrics as base
import coast_quality as quality
import coast_temporal as temporal
import coast_wire
from confirmhold_metrics import result
import focal_scope as gate
import focal_wire as wire
from gain_quality import average, center, fmt, sign
from margin_host import require
from probe_host import ROWS
import tide_metrics as tide
from truth_metrics import ERRORS, LIMIT

MASKS = ('vacia', 'multiple', 'unica_coincidente', 'unica_discrepante')
OUTCOMES = ('acierto', 'agotamiento', 'ausencia')
MIN_RESTARTS = 2


class Attempt(NamedTuple):
    """Una decision primaria SF5 por ruta. El indice PH identifica la captura en su reinicio."""
    session: str
    i: int
    arm: str
    identity: bool
    phase: int
    order: str
    parity: int
    lock: bool
    outcome: str
    absence: str | None
    measure: wire.Measurement


def mask_class(mask, cfi):
    """Compara el intento con una mascara univoca sin inferir el contenido de la asignacion."""
    require(type(mask) is int and 0 <= mask < 8 and type(cfi) is int and 1 <= cfi <= 3,
            'mascara SF5 o CFI fuera de rango')
    if not mask:
        return 'vacia'
    if mask.bit_count() > 1:
        return 'multiple'
    return 'unica_coincidente' if mask == 1 << (cfi-1) else 'unica_discrepante'


def attempts(session, row):
    """Enlaza C1 y F1 por PH y ruta logica. Una fila vetada no aporta observaciones."""
    if session.reason is not None:
        return ()
    rows = []
    for r, pair in zip(session.slots, wire.unpack(row), strict=True):
        for arm, measure in zip(tide.ARMS, pair, strict=True):
            x = getattr(r.observation, arm)
            outcome = 'acierto' if x.accepted else 'agotamiento' if x.grant else 'ausencia'
            absence = None if x.grant else mask_class(x.mask, measure.cfi)
            rows.append(Attempt(session.name, r.i, arm, r.position.identity, r.position.phase,
                                r.position.order, r.parity, r.observation.lock, outcome, absence, measure))
    counts = base.tally(session.positions)
    for arm in tide.ARMS:
        name = arm.upper()
        for identity, prefix in ((False, ''), (True, 'id_')):
            totals = Counter(r.outcome for r in rows if r.arm == arm and r.identity == identity)
            expected = [counts[prefix+k] for k in (name, 'agotada_'+name, 'ausente_'+name)]
            require([totals[k] for k in OUTCOMES] == expected, 'desenlaces F1 incompatibles con C1')
    return tuple(rows)


def describe_measures(label, rows):
    """El empate viene de la comparacion sin redondear, incluso si el margen registrado vale cero."""
    measures = [r.measure for r in rows]
    frequencies = Counter(m.cfi for m in measures)
    print(label, 'n', len(rows), 'medianas merito margen CFI',
          *(fmt(center(getattr(m, k) for m in measures)) for k in ('merit', 'margin', 'cfi')),
          'CFI 1/2/3', '/'.join(str(frequencies[k]) for k in (1, 2, 3)),
          'empates', sum(m.tie for m in measures))


def affected(rows):
    """La misma PH en ambas rutas solo aporta una posicion y un reinicio a la clase."""
    positions = {(r.session, r.i) for r in rows}
    return len(rows), len(positions), len({name for name, _ in positions})


def strata(prefix, rows):
    """Desglosa cada desenlace sin seleccionar las posiciones que tienen asignacion."""
    for field, values in (('phase', sorted({r.phase for r in rows})),
                          ('order', base.ORDERS), ('lock', (False, True))):
        for value in values:
            group = [r for r in rows if getattr(r, field) == value]
            for key in OUTCOMES:
                describe_measures(f'{prefix} {field} {value} {key}', [r for r in group if r.outcome == key])


def describe_focal(label, rows):
    """Publica denominadores de ruta y de captura separados para comparaciones e identidades."""
    for identity, title in ((False, 'comparaciones'), (True, 'identidades')):
        group = [r for r in rows if r.identity == identity]
        for arm in tide.ARMS:
            subset = [r for r in group if r.arm == arm]
            prefix = f'F1 {label} {title} {arm.upper()}'
            # Solo un valor estrictamente negativo garantiza que el maximo fue menor que cero.
            signs = Counter(sign(r.measure.merit) for r in subset)
            alternatives = sum(r.measure.merit < 0 and r.measure.cfi != 1 for r in subset)
            print(prefix, 'merito negativo cero_redondeado positivo', signs[-1], signs[0], signs[1],
                  'negativo con CFI distinto de 1', alternatives)
            for key in OUTCOMES:
                describe_measures(f'{prefix} {key}', [r for r in subset if r.outcome == key])
            for key in MASKS:
                describe_measures(f'{prefix} {key}', [r for r in subset if r.absence == key])
            if not identity and subset:
                strata(prefix, subset)
        missing = [r for r in group if r.outcome == 'ausencia']
        unique = [r for r in missing if r.absence in ('unica_coincidente', 'unica_discrepante')]
        counts = {'ausencia': missing, 'unica': unique, **{k: [r for r in missing if r.absence == k]
                                                            for k in MASKS}}
        for key, selected in counts.items():
            print('SF5', label, title, key, 'lecturas posiciones reinicios', *affected(selected))


def verdict(rows):
    """Distingue la refutacion por un caso de la repeticion que motiva otro contraste."""
    comparisons = [r for r in rows if not r.identity]
    required = {f'{Path(name).stem}/S{i+1}' for name in gate.SERIES for i in range(len(gate.OUTPUTS[name]))}
    expected = {(name, i, arm) for name in required for i in range(gate.CALIBRATION, gate.SLOTS)
                if not coast_wire.identity((i-gate.CALIBRATION)//2) for arm in tide.ARMS}
    require(len(required) == base.RESETS and len(comparisons) == len(expected)
            and {(r.session, r.i, r.arm) for r in comparisons} == expected, 'serie FOCAL incompleta')
    missing = [r for r in comparisons if r.outcome == 'ausencia']
    matches = [r for r in missing if r.absence == 'unica_coincidente']
    different = [r for r in missing if r.absence == 'unica_discrepante']
    if not missing:
        status = 'indeterminada sin ausencias'
    elif not (matches or different):
        status = 'indeterminada sin candidato unico'
    elif matches:
        status = 'refutada por coincidencia'
    else:
        status = 'compatible solo con los casos observados'
    print('Discordancia universal en ausencias SF5 con candidato unico', status)
    readings, positions, restarts = affected(different)
    print('Contraste ulterior', 'justificado' if restarts >= MIN_RESTARTS else 'sin justificar',
          'lecturas posiciones reinicios', readings, positions, restarts, 'minimo de reinicios', MIN_RESTARTS)


class Trial(NamedTuple):
    """Retiene el calendario de los reinicios vetados y deja sus mediciones fuera del contraste."""
    session: quality.Session
    rows: tuple
    pairs: list
    profiles: dict


class Matched(NamedTuple):
    """Separa la cobertura de cada muestra de las diferencias de medianas por estrato."""
    strata: tuple
    available: tuple
    selected: tuple
    delta: tuple


def matched(first, second):
    """Resta segundo menos primero y promedia con un voto por estrato, sin imputar ausentes."""
    common = sorted(first.keys() & second.keys())
    available = tuple(sum(map(len, group.values())) for group in (first, second))
    selected = tuple(sum(len(group[k]) for k in common) for group in (first, second))
    delta = tuple(average(center(x[j] for x in second[k])-center(x[j] for x in first[k])
                          for k in common) for j in range(2))
    return Matched((len(first), len(second), len(common)), available, selected, delta)


def show_matched(label, c):
    """Indica las lecturas cubiertas antes de mostrar la media de las diferencias."""
    print(label, 'estratos inicial final comunes', *c.strata, 'lecturas',
          *(f'{n}/{d}' for n, d in zip(c.selected, c.available, strict=True)),
          'cambio', *(fmt(x) for x in c.delta))


def control_contrast(rows, arm, by_lock):
    """En una sesion compara aciertos con ausencias sin exigir una geometria no observable."""
    require(arm in tide.ARMS and len({r.session for r in rows}) == 1, 'cruce PCFICH fuera de sesion')
    missing, hits = defaultdict(list), defaultdict(list)
    for r in rows:
        if r.arm != arm or r.identity or r.outcome == 'agotamiento':
            continue
        key = (r.phase, r.order, r.parity) + ((r.lock,) if by_lock else ())
        group = hits if r.outcome == 'acierto' else missing
        group[key].append((r.measure.merit, r.measure.margin))
    return matched(missing, hits)


def control_summary(trials):
    """Cada reinicio con cobertura pesa igual incluso si tiene mas ausencias o estratos."""
    for arm in tide.ARMS:
        for by_lock in (False, True):
            label = f'PCFICH {arm.upper()} acierto-ausencia ' + ('con_prefijo' if by_lock else 'base')
            results = []
            for t in trials:
                if t.session.reason is not None:
                    continue
                c = control_contrast(t.rows, arm, by_lock)
                show_matched(f'{label} {t.session.name}', c)
                results.append(c)
            eligible = [c for c in results if c.strata[2]]
            print(label, 'reinicios comparables admitidos previstos', len(eligible), len(results), len(trials),
                  'ausencias cubiertas', sum(c.selected[0] for c in results), 'de',
                  sum(c.available[0] for c in results), 'media merito margen',
                  *(fmt(average(c.delta[j] for c in eligible)) for j in range(2)))


def assigned(session, arm, quarter):
    """Usa toda asignacion de esta ruta con su propia geometria, fase y RV aun si la otra falta."""
    require(arm in tide.ARMS and session.reason is None, 'sesion o ruta sin verificar')
    groups, accepted = defaultdict(list), 0
    for r in session.slots:
        if r.position.identity:
            continue
        x = getattr(r.observation, arm)
        if x.grant:
            key = x.geometry, r.position.order, r.parity
            if quarter:
                key += ((r.i-gate.CALIBRATION)//quality.QUARTER,)
            groups[key].append((x.t11, temporal.dispersion(x)))
            accepted += x.accepted
    return accepted, groups


def session_contrasts(sessions, arm, quarter):
    """Compara todos los pares del mismo modo. Solo el total aceptado orienta la resta."""
    label = f'Sesiones {arm.upper()} ' + ('con_cuarto' if quarter else 'base')
    n = Counter()
    groups = {s.name: assigned(s, arm, quarter) for s in sessions if s.reason is None}
    for first, second in combinations(sessions, 2):
        if first.mode != second.mode:
            continue
        n['previstos'] += 1
        if first.reason is not None or second.reason is not None:
            continue
        n['admitidos'] += 1
        a, b = first.name, second.name
        if groups[a][0] == groups[b][0]:
            print(label, a, b, 'empate de aciertos', groups[a][0])
            n['empates'] += 1
            continue
        if groups[a][0] > groups[b][0]:
            a, b = b, a
        c = matched(groups[a][1], groups[b][1])
        show_matched(f'{label} {b} menos {a} aciertos {groups[b][0]} {groups[a][0]}', c)
        if not c.strata[2]:
            n['sin_cruce'] += 1
            continue
        t11, lower = c.delta
        n['comparables'] += 1
        n['mayor_T11'] += t11 > 0
        n['menor_L'] += lower < 0
        n['ambos'] += t11 > 0 and lower < 0
    keys = ('previstos', 'admitidos', 'empates', 'sin_cruce', 'comparables', 'mayor_T11', 'menor_L', 'ambos')
    require(n['admitidos'] == n['empates']+n['sin_cruce']+n['comparables'], 'pares FOCAL incompatibles')
    print(label, *(f'{k} {n[k]}' for k in keys))
    return n


def trial(name, i, row, reason, coverage):
    """Reutiliza el calendario, los estratos y los cruces temporales de TIDE."""
    plan = tide.gate.original(gate.original(name))
    s = quality.analyze(plan, i, row, reason)._replace(name=f'{Path(name).stem}/S{i+1}')
    print('Reinicio', s.name, 'modo', s.mode, 'inv', s.inv, 'integridad', result(reason is None))
    if reason is None:
        coverage.update(gate.validate(row, i, name))
        pairs = temporal.match(s.positions, row)
    else:
        print(s.name, 'exclusion', reason)
        tide.diagnostic(row)
        pairs = []
    rows = attempts(s, row)
    quality.describe(s.name, [s], technical=False)
    temporal.contrast(s.name+' B-A', s.positions)
    temporal.temporal(s.name, pairs, temporal.PLANNED)
    profiles = {arm: tide.profile(s, arm) for arm in tide.ARMS}
    if rows:
        describe_focal(s.name, rows)
    return Trial(s, rows, pairs, profiles)


def summarize(label, trials):
    """Separa la calidad por reinicio de las frecuencias por lectura y posicion."""
    sessions = [t.session for t in trials]
    rows = [r for t in trials for r in t.rows]
    pairs = [p for t in trials for p in t.pairs]
    profiles = {arm: [t.profiles[arm] for t in trials] for arm in tide.ARMS}
    tide.summarize(label, sessions, pairs, profiles)
    temporal.contrast(label+' B-A', [p for s in sessions for p in s.positions])
    describe_focal(label, rows)
    return rows


@gate.scope()
def report(path):
    """Audita controles, bloque A o ambas series desde B con el historial y el plan originales."""
    path = Path(path)
    joint, technical = path.name == gate.SERIES[1], path.name == gate.CONTROL
    if joint:
        names = gate.SERIES
        inputs, intact = gate.evaluate(path)
    else:
        names, inputs = (path.name,), (gate.read_series(path),)
        intact = not inputs[0][1]
    print('FOCAL control tecnico fuera del contraste' if technical else 'FOCAL control previo PASS y excluido')
    print('Reserva historica Y1', gate.HISTORY[96], 'prefijos de 96 y', gate.HISTORY[gate.SLOTS], 'de 104')
    print('Merito firmado, margen, T D L en unidades de 0.0001. CFI sin escala. Empate exacto.')
    print('Calidad B-A a igual geometria. Medianas y signos positivo/igual/negativo', *quality.FIELDS)
    print('L pondera por componentes antes del peso W. No mide EVM. N/D sin observaciones comparables.')
    print('Diferencias de medianas por estrato comun y separacion de aciertos y agotamientos', *tide.FIELDS)
    print('PH i e i +', temporal.GAP, 'por ruta. Matrices 11 10 01 00. dT11 y dL en unidades naturales.')
    print('B-A solo en cambios de inicio y con geometria comun. Orden logico de rutas A y B.')
    coverage, trials = Counter(), []
    for name, (data, invalid) in zip(names, inputs, strict=True):
        print('Archivo', name, 'imagen', data['sha256'])
        block = []
        for i in range(len(gate.OUTPUTS[name])):
            row = data['sessions'][i] if i < len(data['sessions']) else None
            block.append(trial(name, i, row, invalid.get(i), coverage))
        if not technical:
            tide.crosses([t.session for t in block])
        if joint:
            summarize(Path(name).stem, block)
        trials.extend(block)
    rows = summarize('Total', trials)
    if not technical:
        print('PCFICH primario por suma de magnitudes. Cambios de merito y margen por estratos.')
        control_summary(trials)
    if joint:
        print('Mayor menos menor numero de aciertos. Cambios T11 y L. Los pares comparten reinicios.')
        for arm in tide.ARMS:
            for quarter in (False, True):
                session_contrasts([t.session for t in trials], arm, quarter)
    slots = [r for t in trials for r in t.session.slots]
    for field, keys in (('mode', base.MODES), ('phase', base.PHASES), ('order', base.ORDERS)):
        for key in keys:
            quality.calendar(f'{field} {key}', [r for r in slots if getattr(r.position, field) == key])
    total = len(trials)
    valid = sum(t.session.reason is None for t in trials)
    n = total*gate.SLOTS
    expected = dict(Y1=2*n, C1=coast_wire.COPIES*total, F1=wire.COPIES*total, SF5=n, SF6=n,
                    PROBE=ROWS*total, pares=gate.PAIRS*total, celdas=16*total)
    print('Cobertura validada', *(f'{k} {coverage[k]}/{v}' for k, v in expected.items()))
    intact = intact and valid == total and all(coverage[k] == v for k, v in expected.items())
    print('Integridad FOCAL', result(intact), f'{valid}/{total}')
    print('96/286 ocasiones por reinicio admitido, paso de 120 ms. Sin dictamen de continuidad a 40 ms.',
          'Limite en ciclos', LIMIT)
    print('La mascara SF5 no demuestra recuperacion ni identifica una causa fisica.')
    if technical:
        print('Control tecnico FOCAL', result(intact))
    elif not joint:
        print('Bloque A', result(intact), 'B sigue previsto incluso con vetos en A')
    elif not intact:
        print('Solo descriptivo. Sin decision por cobertura o integridad.')
    else:
        tide.verdict([r.position for r in slots])
        verdict(rows)
    return intact


def self_test():
    """Ejecuta la bateria de metricas exclusivamente en memoria y exige pruebas presentes."""
    import unittest
    import focal_metrics_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(focal_metrics_test)
    require(suite.countTestCases() > 0, 'sin pruebas de metricas FOCAL')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


def main(args):
    """El estado de salida refleja la integridad y es independiente de la hipotesis fisica."""
    if len(args) != 1:
        print('focal_metrics.py --self-test |', ' | '.join(gate.OUTPUTS), file=sys.stderr)
        return 2
    try:
        ok = self_test() if args[0] == '--self-test' else report(args[0])
        return 0 if ok else 2
    except (OSError, RecursionError, *ERRORS):
        print('Auditoria FOCAL FAIL. Registro, imagen o antecedentes no verificables.')
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
