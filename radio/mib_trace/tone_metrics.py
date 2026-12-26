# SPDX-License-Identifier: AGPL-3.0-or-later
"""Evalua el contraste TONE sobre las mismas asignaciones sin mezclar sus pilotos."""
from collections import Counter
from dataclasses import dataclass, replace
from fractions import Fraction
from pathlib import Path
from statistics import median
import sys

import boundary_metrics as boundary
import tone_host as host
import truth_metrics as truth
from margin_host import require

PAIR_FIELDS = ('previstas', 'sin_verificar', 'primera', 'ambas', 'segunda_sola',
               'rescatadas', 'sin_exito', 'exito', 'fiables', 'crc_fallido',
               'sin_confianza', 'sumas', 'aceptadas_sin_suma', 'aceptadas_con_suma')
QUALITY_FIELDS = ('D0', 'D1', 'D11', 'T01', 'T23', 'T11')
VOTES = 5
GAIN = 18


@dataclass(frozen=True)
class Measurement:
    """Cada asignacion tiene dos dispersiones y un solo estimador activo de pilotos."""
    a: tuple
    b: tuple
    raw: tuple
    common: tuple

    def delta(self):
        """Los pilotos comparan el estimador con su origen y nunca los dos metodos."""
        return tuple(y - x for x, y in zip(self.a + self.raw, self.b + self.common, strict=True))

    def scores(self, arm):
        """Orden de TRUTH para los cruces de signos con la ruta realmente decodificada."""
        t01, t23, t11 = self.common
        d0, d1, d11 = self.b if arm else self.a
        return t11, d11, t23, d1, t01, d0


def measure(row, i):
    """Conserva las verificaciones de geometria de SPAN sin usar su selector de T."""
    require(i >= host.CALIBRATION and row['join'][i]['trust'], 'medida sin asignacion activa')
    truth.match(row, i)
    q, m, z = (row[group][i] for group in ('qual', 'smt', 'span'))
    return Measurement((q['d0'], q['d1'], z['d11a']), (m['d0'], m['d1'], z['d11b']),
                       (q['t01'], z['t23a'], z['t11a']), (m['t01'], z['t23b'], z['t11b']))


def validate(row, index, seen):
    """Valida las copias de TR1 e Y1 y vuelve a asociar la calidad de cada primera."""
    host.boundary.audit_boundary(row)
    coverage, ticks, original = truth.validate(row, index)
    # Solo entra en el historial un barrido verificado en sus dos rondas.
    sweep = tuple(row['transport']['packets'])
    require(sweep not in seen, 'barrido Y1 ya utilizado')
    arms, pairs, quality = ([], []), (Counter(), Counter()), []
    for i in truth.FIRST:
        arm = row['span'][i]['b']
        reading = original[arm][len(arms[arm])]
        a, b = row['join'][i:i+2]
        first, second = a['accepted'], b['accepted']
        hit = int(first or second)
        count = pairs[arm]
        count.update(previstas=1, primera=first, ambas=first * second,
                     segunda_sola=int(second and not first and not b['used']),
                     rescatadas=int(reading.outcome == 'rescatada'), sin_exito=1-hit, exito=hit)
        for pos, j in ((i, a), (i+1, b)):
            count.update(fiables=j['trust'], sin_confianza=1-j['trust'], sumas=j['used'],
                         crc_fallido=j['trust']-row['ph'][pos]['crc'],
                         aceptadas_sin_suma=j['accepted'] * (1-j['used']),
                         aceptadas_con_suma=j['accepted'] * j['used'])
            if j['trust']:
                sample = measure(row, pos)
                quality.append(sample)
                if pos == i:
                    # Descarta la antigua asociacion de T cruda con A incluso si el CRC fallo.
                    reading = replace(reading, quality=sample.scores(arm))
        arms[arm].append(reading)
    for c in pairs:
        require(c['previstas'] == truth.PLANNED and c['fiables'] + c['sin_confianza'] == 2 * truth.PLANNED
                and c['exito'] == c['primera'] + c['segunda_sola'] + c['rescatadas']
                and c['aceptadas_con_suma'] == c['rescatadas']
                and c['aceptadas_sin_suma'] == c['primera'] + c['segunda_sola'] + c['ambas'],
                'recuento incoherente de parejas')
    seen.add(sweep)
    return coverage, ticks, arms, pairs, quality


def centers(rows):
    """La mediana de las diferencias emparejadas conserva incluso los medios puntos."""
    return tuple(median(column) for column in zip(*rows, strict=True)) if rows else ()


def favorable(delta):
    """Las seis mejoras tienen que coincidir en el mismo reinicio."""
    return len(delta) == 6 and max(delta[:3]) < 0 and min(delta[3:]) > 0


def quality_decision(votes, pooled):
    """Las dos ultimas zonas requieren tambien mejora en la muestra agrupada."""
    return votes >= VOTES and len(pooled) == 6 and pooled[2] < 0 and pooled[5] > 0


def pair_decision(wins, gain):
    """El numero de victorias y la ventaja en parejas son requisitos simultaneos."""
    return wins >= VOTES and gain >= GAIN


def report_quality(groups):
    """Separa las medianas observadas por metodo de las diferencias sobre cada asignacion."""
    print('Medianas D0 D1 D11 por metodo y T01 T23 T11 por estimador. Unidades del registro.')
    print('sesion fiables D_A D_B T_cruda T_comun diferencias D_B-A y T_comun-cruda', *QUALITY_FIELDS)
    pooled = [s for group in groups for s in group]
    votes = 0
    for name, group in [*enumerate(groups, 1), ('total', pooled)]:
        delta = centers([s.delta() for s in group])
        raw = [centers([getattr(s, key) for s in group]) for key in ('a', 'b', 'raw', 'common')]
        print(name, len(group), *(v or 'N/D' for v in raw), delta or 'N/D',
              'simultanea', int(favorable(delta)) if group else 'N/D')
        if name != 'total':
            votes += favorable(delta)
    print('Calidad simultanea', f'{votes}/{len(groups)}', 'agrupadas D11 T11',
          (delta[2], delta[5]) if delta else 'N/D')
    return quality_decision(votes, delta)


def report_pairs(groups):
    """La segunda sola cuenta para la pareja y nunca sirve como referencia de la primera."""
    print('Parejas. Primera incluye ambas. Las columnas desde fiables cuentan oportunidades.')
    print('sesion brazo', *PAIR_FIELDS)
    totals = (Counter(), Counter())
    wins = 0
    for index, pair in enumerate(groups, 1):
        if pair is None:
            pair = [Counter(previstas=truth.PLANNED, sin_verificar=truth.PLANNED) for _ in 'AB']
        else:
            wins += pair[1]['exito'] > pair[0]['exito']
        for arm, c in enumerate(pair):
            totals[arm].update(c)
            print(index, 'AB'[arm], *(c[key] for key in PAIR_FIELDS))
    for arm, c in enumerate(totals):
        print('total', 'AB'[arm], *(c[key] for key in PAIR_FIELDS))
    gain = totals[1]['exito'] - totals[0]['exito']
    print('Ventaja observada de B en parejas', gain, 'victorias', f'{wins}/{len(groups)}')
    return pair_decision(wins, gain)


def report_first(sessions):
    """Contrasta primeras fiables aceptadas y fallidas sin atribuir una lectura a otro brazo."""
    print('Primeras fiables por desenlace. Medianas en el metodo activo. Sin efecto en la seleccion.')
    print('sesion brazo desenlace n T11 D11 T23 D1 T01 D0')
    for arm, method in enumerate('AB'):
        pooled = [r for arms in sessions if arms for r in arms[arm]]
        for name, readings in [*((i, arms[arm] if arms else []) for i, arms in enumerate(sessions, 1)),
                               ('total', pooled)]:
            for hit in (True, False):
                batch = [r.quality for r in readings if r.quality and (r.outcome == 'directa') == hit]
                print(name, method, 'directa' if hit else 'fallida', len(batch), centers(batch) or 'N/D')


def result(flag):
    """Usa la misma etiqueta para cada criterio independiente."""
    return 'PASS' if flag else 'FAIL'


def audit(data, control, seen):
    """Mantiene cada reinicio en su lugar y excluye todas las copias del calculo posterior."""
    order = host.CHECK_ORDER if control else host.ORDER
    resets = len(order)
    require(data['order'] == order, 'orden TONE incorrecto')
    host.check_image(data['sha256'])
    rows = data['sessions']
    require(isinstance(rows, list) and len(rows) <= resets, 'serie TONE inesperada')
    print('Control previo' if control else 'Serie independiente', 'SHA256 tone.bin', data['sha256'])
    coverage, ticks = Counter(), []
    sessions, pairs, quality = [None] * resets, [None] * resets, [[] for _ in order]
    calls = cycles = peak = useful = 0
    for i in range(resets):
        try:
            require(i < len(rows), 'sin iniciar')
            row = rows[i]
            boundary.report_reservation(row, i)
            counts, times, sessions[i], pairs[i], quality[i] = validate(row, i, seen)
        except truth.ERRORS as exc:
            print('sesion', i+1, 'FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
            continue
        coverage.update(counts)
        ticks.extend(times)
        signed = sum(r.rate is not None for arm in sessions[i] for r in arm)
        useful += signed > 0
        tr = row['truth']
        calls += tr['calls']
        cycles += tr['cycles']
        peak = max(peak, tr['peak'])
        cal = row['join'][:host.CALIBRATION]
        print('sesion', i+1, 'validada', dict(counts), 'referencias con signo', signed,
              'llamadas ciclos pico', tr['calls'], tr['cycles'], tr['peak'],
              'calibracion total fiables aceptadas', len(cal), sum(j['trust'] for j in cal),
              sum(j['accepted'] for j in cal), truth.base.timing(times),
              'excesos ciclos', dict(truth.excess(times)))

    n = host.SLOTS * resets
    expected = Counter(TR1=resets * truth.GROUPS * len(truth.VERSIONS), pares=resets * len(truth.FIRST),
                       Y1=2*n, SF5=n, SF6=n, PROBE=4*resets, dt=n-resets)
    valid = sum(arms is not None for arms in sessions)
    intact = valid == resets and coverage == expected
    print('Cobertura validada', *(f'{k} {coverage[k]}/{v}' for k, v in expected.items()))
    print('Llamadas ciclos pico', calls, cycles, peak, 'ciclos por llamada',
          truth.number(Fraction(cycles, calls) if calls else None))
    print(truth.base.timing(ticks), 'limite en ciclos', truth.LIMIT,
          'excesos ciclos y frecuencia', dict(truth.excess(ticks)))
    within = sum(0 < t <= truth.LIMIT for t in ticks)
    on_time = within == len(ticks) == expected['dt']
    print('Referencia interna condicionada a la decodificacion. No estima BER. Cruces dependientes.')
    orientation = truth.report_signs(sessions)
    print('Integridad TONE', result(intact), f'{valid}/{resets}')
    print('Reinicios con referencia util', f'{useful}/{resets}')
    print('Orientacion de directas verificadas', result(orientation))
    print('Objetivo 40 ms', result(on_time), 'dentro del limite', f"{within}/{expected['dt']}",
          'medidos', len(ticks), 'excesos', len(ticks)-within)
    if control:
        # El objetivo de tiempo y la ventaja de B no condicionan el control previo.
        enabled = intact and useful == resets and orientation
        print('Control previo TONE', result(enabled))
        return enabled

    pair_ok = report_pairs(pairs)
    quality_ok = report_quality(quality)
    report_first(sessions)
    print('B principal, A descriptivo. La diferencia de signos no compara ecualizadores.')
    truth.report_method(sessions, 0)
    scores = truth.report_method(sessions, 1)
    positive = truth.decision(scores, intact, orientation)
    print('Calidad emparejada', result(intact and quality_ok))
    print('Aceptacion por parejas', result(intact and pair_ok))
    print('Contraste B rescatadas menos directas', result(positive), truth.summary(scores))
    passed = intact and orientation and quality_ok and pair_ok and positive and on_time
    print('Seleccion TONE', result(passed))
    return passed


def report(path):
    """Solo comparte el registro de duplicados entre el control y la serie posterior."""
    path = Path(path)
    require(path.name in host.OUTPUTS, 'archivo TONE desconocido')
    host.configure()
    seen = set()
    if not audit(boundary.load(path.with_name(host.CONTROL)), True, seen):
        return False
    return path.name == host.CONTROL or audit(boundary.load(path), False, seen)


def self_test():
    """Prueba los criterios, el lector y los fallos en memoria sin puertos ni capturas."""
    import unittest
    import tone_reader_test

    truth.self_test()
    suite = unittest.defaultTestLoader.loadTestsFromModule(tone_reader_test)
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('tone_metrics.py tonecheck.json | tone.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *truth.ERRORS) as exc:
        print('Auditoria TONE FAIL', exc)
        sys.exit(2)
