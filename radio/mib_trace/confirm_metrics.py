# SPDX-License-Identifier: AGPL-3.0-or-later
"""Revalida CONFIRM y separa integridad, cadencia, calidad, parejas y signos."""
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path
import sys

import balance_metrics as balance
import boundary_metrics as boundary
import confirm_host as host
import scratch_pairs
import span_metrics as span
import truth_metrics as truth
from margin_host import require
# Solo se comparten los formatos descriptivos y el criterio de exito por pareja.
from tone_metrics import GAIN, VOTES, centers, pair_decision, report_first, report_pairs, result

QUALITY_FIELDS = ('D0', 'D1', 'T01', 'T23', 'T11', 'D11')


@dataclass(frozen=True)
class Measurement:
    """Las dos rutas conservan el orden de las seis coordenadas de SPAN."""
    a: tuple
    b: tuple

    def delta(self):
        """Compara las dos mediciones de cada asignacion antes de calcular medianas."""
        return tuple(y - x for x, y in zip(self.a, self.b, strict=True))

    def scores(self, arm):
        """TRUTH y BALANCE utilizan los pilotos propios del metodo activo."""
        d0, d1, t01, t23, t11, d11 = self.b if arm else self.a
        return t11, d11, t23, d1, t01, d0


def measure(row, i):
    """Verifica geometria, direccion y correspondencia con la seleccion de SPAN."""
    require(i >= host.CALIBRATION and row['join'][i]['trust'], 'medida sin asignacion activa')
    delta, actual, _ = span.match(row, i)
    q, m, z = (row[k][i] for k in ('qual', 'smt', 'span'))
    sample = Measurement((q['d0'], q['d1'], q['t01'], z['t23a'], z['t11a'], z['d11a']),
                         (m['d0'], m['d1'], m['t01'], z['t23b'], z['t11b'], z['d11b']))
    require(sample.delta() == delta and sample.scores(z['b']) == tuple(actual[j] for j in (8, 4, 3, 1, 2, 0)),
            'coordenadas SPAN incoherentes')
    return sample


def validate(row, index, seen):
    """Admite solo rondas integras y conserva primeras fiables aunque no haya referencia."""
    host.boundary.audit_boundary(row)
    coverage, ticks, arms = truth.validate(row, index)
    sweep = tuple(row['transport']['packets'])
    require(sweep not in seen, 'barrido Y1 ya utilizado')
    pairs, quality = (Counter(), Counter()), []
    for i in truth.FIRST:
        arm = row['span'][i]['b']
        count = pairs[arm]
        pos = count['previstas']
        reading = arms[arm][pos]
        first, second = row['join'][i:i+2]
        a, b = first['accepted'], second['accepted']
        hit = int(a or b)
        count.update(previstas=1, primera=a, ambas=a*b, exito=hit, sin_exito=1-hit,
                     segunda_sola=int(b and not a and not second['used']),
                     rescatadas=int(reading.outcome == 'rescatada'))
        for k, j in ((i, first), (i+1, second)):
            count.update(fiables=j['trust'], sin_confianza=1-j['trust'], sumas=j['used'],
                         crc_fallido=j['trust']-row['ph'][k]['crc'],
                         aceptadas_sin_suma=j['accepted']*(1-j['used']),
                         aceptadas_con_suma=j['accepted']*j['used'])
            if j['trust']:
                sample = measure(row, k)
                quality.append(sample)
                if k == i:
                    scores = sample.scores(arm)
                    require(not reading.quality or scores == reading.quality, 'calidad TRUTH distinta')
                    arms[arm][pos] = replace(reading, quality=scores)
    for c in pairs:
        require(c['previstas'] == truth.PLANNED and c['fiables'] + c['sin_confianza'] == 2*truth.PLANNED
                and c['exito'] == c['primera'] + c['segunda_sola'] + c['rescatadas']
                and c['aceptadas_con_suma'] == c['rescatadas']
                and c['aceptadas_sin_suma'] == c['primera'] + c['segunda_sola'] + c['ambas'],
                'recuento incoherente de parejas')
    seen.add(sweep)
    return coverage, ticks, arms, pairs, quality


def favorable(delta):
    """Los seis signos deben favorecer a B a la vez y sin empates."""
    return len(delta) == len(QUALITY_FIELDS) and all(span.gain(delta))


def quality_decision(votes, pooled):
    """La cola agrupada requiere T11 mayor y D11 menor en las diferencias."""
    return votes >= VOTES and len(pooled) == len(QUALITY_FIELDS) and pooled[4] > 0 and pooled[5] < 0


def report_quality(groups):
    """La muestra agrupada contiene asignaciones fiables de ambas posiciones."""
    print('Medianas por ruta y diferencias emparejadas en unidades del registro', *QUALITY_FIELDS)
    print('sesion fiables A_cruda B_temporal B_menos_A simultanea')
    pooled = [s for group in groups for s in group]
    votes = 0
    for label, group in [*enumerate(groups, 1), ('total', pooled)]:
        delta = centers([s.delta() for s in group])
        vote = favorable(delta)
        print(label, len(group), centers([s.a for s in group]) or 'N/D',
              centers([s.b for s in group]) or 'N/D', delta or 'N/D', int(vote) if group else 'N/D')
        if label != 'total':
            votes += vote
    print('Calidad simultanea', f'{votes}/{len(groups)}', 'agrupadas T11 D11', delta[4:] or 'N/D')
    return quality_decision(votes, delta)


def report_balance(groups):
    """Distingue observaciones fiables sin contraparte de ausencias y cruces empatados."""
    balance.diagnosis(groups)
    print('Primeras fiables por estrato. Solo dentro del mismo reinicio y metodo.')
    print('sesion brazo aciertos_comparables fallos_comparables aciertos_sin_cruce fallos_sin_cruce')
    for arm, method in enumerate('AB'):
        totals = Counter()
        fields = ('hit', 'miss', 'unmatched_hit', 'unmatched_miss')
        for i, group in enumerate(groups, 1):
            if group is None:
                print(i, method, 'N/D N/D N/D N/D')
                continue
            counts = Counter()
            for key, (miss, hit) in group.items():
                if key[0] == arm:
                    prefix = '' if miss and hit else 'unmatched_'
                    counts[prefix + 'hit'] += len(hit)
                    counts[prefix + 'miss'] += len(miss)
            totals.update(counts)
            print(i, method, *(counts[k] for k in fields))
        print('total', method, *(totals[k] for k in fields))


def audit(data, control, seen):
    """Mantiene la posicion de cada intento y no mezcla los dos conjuntos."""
    order = host.CHECK_ORDER if control else host.ORDER
    resets = len(order)
    require(isinstance(data, dict) and data.get('order') == order, 'orden CONFIRM incorrecto')
    host.check_image(data.get('sha256'))
    rows = data.get('sessions')
    require(isinstance(rows, list) and len(rows) <= resets, 'serie CONFIRM inesperada')
    print('Control previo' if control else 'Serie independiente', 'SHA256 confirm.bin', data['sha256'])
    coverage, ticks = Counter(), []
    sessions, pairs, groups = [None]*resets, [None]*resets, [None]*resets
    quality = [[] for _ in order]
    calls = cycles = peak = useful = 0
    for i in range(resets):
        try:
            require(i < len(rows), 'sin iniciar')
            row = rows[i]
            boundary.report_reservation(row, i)
            counts, times, arms, pair, samples = validate(row, i, seen)
            # El contraste de desenlace se forma desde Y1 sin exigir una medida TR1.
            groups[i] = scratch_pairs.strata(row)
        except truth.ERRORS as exc:
            print('sesion', i+1, 'FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
            continue
        sessions[i], pairs[i], quality[i] = arms, pair, samples
        coverage.update(counts)
        ticks.extend(times)
        signed = sum(r.rate is not None for arm in arms for r in arm)
        useful += signed > 0
        tr = row['truth']
        calls += tr['calls']
        cycles += tr['cycles']
        peak = max(peak, tr['peak'])
        cal = row['join'][:host.CALIBRATION]
        print('sesion', i+1, 'validada', dict(counts), 'referencias con signo', signed,
              'llamadas ciclos pico', tr['calls'], tr['cycles'], tr['peak'],
              'calibracion total fiables aceptadas', len(cal), sum(j['trust'] for j in cal),
              sum(j['accepted'] for j in cal), balance.timing(times), 'excesos ciclos', dict(truth.excess(times)))

    n = resets * host.SLOTS
    expected = Counter(TR1=resets*truth.GROUPS*len(truth.VERSIONS), pares=resets*len(truth.FIRST),
                       Y1=2*n, SF5=n, SF6=n, PROBE=4*resets, dt=n-resets)
    valid = sum(arms is not None for arms in sessions)
    intact = valid == resets and coverage == expected
    within = sum(0 < t <= truth.LIMIT for t in ticks)
    on_time = within == len(ticks) == expected['dt']
    print('Cobertura validada', *(f'{k} {coverage[k]}/{v}' for k, v in expected.items()))
    print('Llamadas ciclos pico', calls, cycles, peak, 'ciclos por llamada',
          truth.number(Fraction(cycles, calls) if calls else None))
    print(balance.timing(ticks), 'limite en ciclos', truth.LIMIT,
          'excesos ciclos y frecuencia', dict(truth.excess(ticks)))
    print('Referencia interna condicionada a la decodificacion. No estima BER. Cruces dependientes.')
    orientation = truth.report_signs(sessions)
    print('Integridad CONFIRM', result(intact), f'{valid}/{resets}')
    print('Reinicios con referencia util', f'{useful}/{resets}')
    print('Orientacion de directas verificadas', result(orientation))
    print('Objetivo 40 ms', result(on_time), 'dentro del limite', f"{within}/{expected['dt']}",
          'medidos', len(ticks), 'excesos', len(ticks)-within)
    if control:
        # El tiempo y la ventaja en parejas no deciden el control tecnico.
        enabled = intact and useful == resets and orientation
        print('Control previo CONFIRM', result(enabled))
        return enabled

    pair_ok = report_pairs(pairs)
    quality_ok = report_quality(quality)
    report_first(sessions)
    report_balance(groups)
    print('B principal y A descriptivo. El contraste de signos no compara metodos.')
    truth.report_method(sessions, 0)
    scores = truth.report_method(sessions, 1)
    positive = truth.decision(scores, intact, orientation)
    print('Calidad emparejada', result(intact and quality_ok))
    print('Aceptacion por parejas', result(intact and pair_ok))
    print('Contraste B rescatadas menos directas', result(positive), truth.summary(scores))
    passed = intact and orientation and on_time and quality_ok and pair_ok and positive
    print('Seleccion CONFIRM', result(passed))
    return passed


def report(path):
    """Reproduce primero el control y comparte exclusivamente el registro de duplicados."""
    path = Path(path)
    require(path.name in host.OUTPUTS, 'archivo CONFIRM desconocido')
    host.configure()
    require((truth.RESETS, truth.PLANNED, truth.LIMIT, VOTES, GAIN) == (8, 22, 9600000, 5, 18)
            and tuple(k.upper() for k in span.DIMS) == QUALITY_FIELDS, 'criterios CONFIRM incompatibles')
    seen = set()
    if not audit(boundary.load(path.with_name(host.CONTROL)), True, seen):
        return False
    return path.name == host.CONTROL or audit(boundary.load(path), False, seen)


def self_test():
    """Simula los dos planes y los vetos sin imagen, capturas ni puerto."""
    import unittest
    import confirm_reader_test

    truth.self_test()
    suite = unittest.defaultTestLoader.loadTestsFromModule(confirm_reader_test)
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('confirm_metrics.py confirmcheck.json | confirm.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *truth.ERRORS) as exc:
        print('Auditoria CONFIRM FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
