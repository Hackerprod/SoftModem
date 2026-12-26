# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita TRUTH offline y contrasta signos de primeras lecturas con referencia."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
import json
from pathlib import Path
from statistics import mean
import sys

import balance_metrics as base
from balance_metrics import FIRST, OUTCOMES, PLANNED, RESETS, ZONES, number, unique_fields
from margin_host import require
from pairsib_host import RV
from probe_host import CYCLES_MS
from span_metrics import match
from truth_host import GROUPS, MISSING, VERSIONS, audit_truth, check_image

LIMIT = 40 * CYCLES_MS
REFERENCES = ('directa', 'rescatada')
CLASSES = (*REFERENCES, 'sin_referencia', 'sin_confianza', 'sin_verificar')
ERRORS = (KeyError, ValueError, IndexError, TypeError, AttributeError, ArithmeticError)


def average(values):
    """Mantiene los empates exactos y no reemplaza las tasas ausentes por cero."""
    observed = [v for v in values if v is not None]
    return mean(observed) if observed else None


@dataclass(frozen=True)
class Reading:
    """Una primera observacion conserva su estrato y su propia calidad."""
    outcome: str
    label: tuple
    quality: tuple = ()
    bits: int = 0
    err: int = 0
    zero: int = 0
    rot: int = 0

    @property
    def rate(self):
        """Los ceros carecen de signo y no entran en el denominador de e."""
        signs = self.bits - self.zero
        return Fraction(self.err, signs) if signs else None


def check_masks(row):
    """Confronta las mascaras originales con la asignacion y el CRC de cada CFI."""
    mask = row['mask']
    require(all(type(v) is int and v >= 0 for v in mask.values()), 'contadores MASK invalidos')
    grants = Counter(q['cfi'] for q in row['qual'])
    decoded = Counter(q['cfi'] for q, p in zip(row['qual'], row['ph']) if p['crc'])
    # Sin veto SF6 los cuatro valores simples de SF5 son cero y un bit por CFI.
    choices = Counter()
    for value in range(16):
        choices[{0: 0, 1: 1, 2: 2, 4: 3}.get(value, 4)] += mask[f'm0_{value}']
    for choice in range(5):
        require(sum(mask[f'a{choice}{g}'] for g in range(4)) == choices[choice],
                'inconsistencia MASK SF5')
        for g in range(4):
            n, ok = mask[f'a{choice}{g}'], mask[f'b{choice}{g}']
            require(ok <= n and (not ok or g == choice != 0), 'CRC sin mascara coincidente')
    for g in range(4):
        require(sum(mask[f'a{c}{g}'] for c in range(5)) == grants[g]
                and sum(mask[f'b{c}{g}'] for c in range(5)) == decoded[g], 'totales MASK y CFI')


def classify(row, i):
    """La segunda sola nunca sirve de referencia ni sustituye una directa."""
    p, s = row['ph'][i:i+2]
    j, k = row['join'][i:i+2]
    phase = 2 * (row['mode'] - 2)
    if j['trust']:
        require(p['grant'] and not p['veto'] and p['phase'] == phase and p['rv'] == RV[phase],
                f'primera fuente invalida en {i}')
    if k['used']:
        # JOIN.used certifica el periodo comun en placa. No se exporta la trama absoluta.
        require(j['trust'] and not p['crc'] and s['step'] == 2 and s['dt'] > 0
                and s['phase'] == phase + 4 and s['rv'] == RV[phase + 4]
                and row['qual'][i]['k'] == row['qual'][i+1]['k'], f'suma incompatible en {i}')
    if j['accepted']:
        return 'directa'
    if not j['trust']:
        return 'sin_confianza'
    return 'rescatada' if k['used'] and k['accepted'] else 'sin_referencia'


def observations(row):
    """Cruza las etiquetas reconstruidas de Y1 con cada triple de TR1."""
    arms = ([], [])
    for i, triple in zip(FIRST, row['truth']['pairs'], strict=True):
        q, p, arm = row['qual'][i], row['ph'][i], row['span'][i]['b']
        label = (row['index'], arm, p['phase'], p['rv'], q['rb'], q['nr'], q['k'], q['cfi'])
        outcome = classify(row, i)
        if outcome not in REFERENCES:
            require(triple == MISSING, f'medida sin referencia en {i}')
            arms[arm].append(Reading(outcome, label))
            continue
        bits = q['k'] - 24
        err, zero, rot = triple
        require(0 <= zero <= bits and 0 <= err <= bits-zero and 0 <= rot <= bits-zero,
                f'medida fuera de rango en {i}')
        d0, d1, t01, t23, d11, _, _, _, t11 = match(row, i)[1]
        scores = (t11, d11, t23, d1, t01, d0)
        arms[arm].append(Reading(outcome, label, scores, bits, err, zero, rot))
    require(all(len(arm) == PLANNED for arm in arms), 'reparto incorrecto de primeras lecturas')
    return arms


def validate(row, index):
    """Reproduce ambos transportes y los vetos antes de admitir el reinicio."""
    coverage, ticks = base.validate(row, index)
    check_masks(row)
    audit_truth(row)
    tr = row['truth']
    arms = observations(row)
    calls = sum(r.outcome in REFERENCES for arm in arms for r in arm)
    require(tr['self'] == 1 and tr['err'] == 0 and tr['count'] == len(FIRST)
            and tr['calls'] == calls and len(tr['packets']) == GROUPS * len(VERSIONS),
            'cobertura o cierre TR1 incorrectos')
    coverage.update(TR1=len(tr['packets']), pares=tr['count'])
    return coverage, ticks, arms


def category(x, y, key):
    """Compara la calidad de quien tiene menor e sin presuponer que sea la directa."""
    tx, dx = x.quality[key:key+2]
    ty, dy = y.quality[key:key+2]
    if x.rate == y.rate or tx == ty or dx == dy:
        return 'tie'
    pilot = (tx > ty) == (x.rate < y.rate)
    data = (dx < dy) == (x.rate < y.rate)
    return ('neither', 'pilot', 'data', 'both')[int(pilot) + 2 * int(data)]


def contrast(readings):
    """Pondera estratos por igual aunque tengan cantidades distintas de cruces."""
    groups = defaultdict(lambda: ([], []))
    for r in readings:
        if r.outcome in REFERENCES:
            groups[r.label][REFERENCES.index(r.outcome)].append(r)
    mixed = 0
    deltas = []
    counts = {zone: Counter() for _, zone in ZONES}
    balances = {zone: [] for _, zone in ZONES}
    for direct, rescued in groups.values():
        if not direct or not rescued:
            continue
        mixed += 1
        d = [r for r in direct if r.rate is not None]
        s = [r for r in rescued if r.rate is not None]
        if not d or not s:
            continue
        deltas.append(mean(r.rate for r in s) - mean(r.rate for r in d))
        for key, zone in ZONES:
            c = Counter(category(x, y, key) for x, y in product(s, d))
            counts[zone].update(c)
            balances[zone].append(Fraction(c['data'] - c['pilot'], len(s) * len(d)))
    return mixed, len(deltas), average(deltas), {
        zone: (counts[zone], average(values)) for zone, values in balances.items()
    }


def series(scores):
    """Solo una serie completa tiene media de ocho. Los empates no suman votos."""
    valid = [v for v in scores if v is not None]
    avg = average(valid)
    return len(valid), sum(v > 0 for v in valid), avg if len(valid) == RESETS else None, avg


def summary(scores):
    """Rotula la media descriptiva aparte de la media prevista."""
    n, wins, full, available = series(scores)
    return (f'positivas {wins}/{n} media8 {number(full)} '
            f'descriptiva {n}/{RESETS} {number(available)}')


def signs(readings):
    """Cuenta tambien las referencias totalmente nulas para la tasa de ceros."""
    n = sum(r.bits for r in readings)
    zero = sum(r.zero for r in readings)
    err = sum(r.err for r in readings)
    rot = sum(r.rot for r in readings)
    signed = sum(r.rate is not None for r in readings)
    return len(readings), signed, n, zero, err, n-zero-err, rot


def oriented(direct):
    """Invertir los signos intercambia errores y aciertos sin cambiar los ceros."""
    _, signed, _, _, err, inverse, rot = signs(direct)
    return signed > 0 and err < inverse and err < rot


def report_signs(sessions):
    """Las tasas de lectura se separan de las tasas agregadas por componente."""
    rows = [r for arms in sessions if arms for arm in arms for r in arm if r.outcome in REFERENCES]
    phases = sorted({2 * (int(mode) - 2) for mode in base.host.ORDER})
    groups = [(f'S{i}', [r for r in rows if r.label[0] == i] if arms else None)
              for i, arms in enumerate(sessions, 1)]
    groups += [(f'fase{p}', [r for r in rows if r.label[2] == p]) for p in phases]
    groups.append(('total', rows))
    print('grupo brazo clase referencias con_signo N ceros err aciertos rot e_media cero_medio e_global cero_global')
    for name, group in groups:
        if group is None:
            print(name, 'sin registro verificable')
            continue
        for arm, method in enumerate('AB'):
            for outcome in REFERENCES:
                batch = [r for r in group if r.label[1] == arm and r.outcome == outcome]
                totals = signs(batch)
                _, _, n, zero, err, _, _ = totals
                print(name, method, outcome, *totals, number(average(r.rate for r in batch)),
                      number(average(Fraction(r.zero, r.bits) for r in batch)),
                      number(Fraction(err, n-zero) if n > zero else None),
                      number(Fraction(zero, n) if n else None))
    print('orientacion grupo directas con_signo N ceros err invertidos rot')
    for name, group in groups:
        if group is None:
            print('orientacion', name, 'N/D')
            continue
        direct = [r for r in group if r.outcome == 'directa']
        print('orientacion', name, *signs(direct))
    return oriented([r for r in rows if r.outcome == 'directa'])


def report_method(sessions, arm):
    """Informa las ausencias y las comparaciones sin mezclar brazos ni reinicios."""
    method = 'AB'[arm]
    print('sesion brazo previstas', *CLASSES, 'mixtos evaluables diferencia_e')
    counts, values, balances = Counter(), [], []
    for i, arms in enumerate(sessions, 1):
        readings = arms[arm] if arms else []
        c = Counter(r.outcome for r in readings) if arms else Counter(sin_verificar=PLANNED)
        mixed, usable, delta, zones = contrast(readings)
        counts.update(c)
        values.append(delta)
        balances.append(zones)
        print(i, method, PLANNED, *(c[k] for k in CLASSES), mixed, usable, number(delta))
    print('total', method, RESETS*PLANNED, *(counts[k] for k in CLASSES), summary(values))
    print('sesion brazo zona cruces ambos solo_T solo_D ninguno empate balance')
    for _, zone in ZONES:
        pooled, scores = Counter(), []
        for i, zones in enumerate(balances, 1):
            c, score = zones[zone]
            pooled.update(c)
            scores.append(score)
            print(i, method, zone, c.total(), *(c[k] for k in OUTCOMES), number(score))
        print('balance descriptivo', method, zone, pooled.total(),
              *(pooled[k] for k in OUTCOMES), summary(scores))
    return values


def excess(ticks):
    """El limite es inclusivo. Incluso un ciclo por encima cuenta sin redondear."""
    return Counter(t - LIMIT for t in ticks if t > LIMIT)


def decision(scores, intact, orientation):
    """El contraste principal de B no depende de los balances descriptivos."""
    _, positives, full, _ = series(scores)
    return intact and orientation and full is not None and full > 0 and positives >= 7


def audit(data):
    """Contrasta la huella local y conserva las ocho posiciones aunque falten datos."""
    host = base.host
    host.configure()
    require((data['order'], host.ORDER, host.INVERSE, host.SLOTS, host.CALIBRATION)
            == ('23232323', '23232323', '00111100', 96, 8), 'plan TRUTH incorrecto')
    check_image(data['sha256'])
    rows = data['sessions']
    require(isinstance(rows, list) and len(rows) <= RESETS, 'serie inesperada')
    print('SHA256 truth.bin', data['sha256'])
    total, ticks, sessions = Counter(), [], [None] * RESETS
    calls = cycles = peak = 0
    for i in range(RESETS):
        try:
            require(i < len(rows), 'sin iniciar')
            coverage, times, sessions[i] = validate(rows[i], i)
        except ERRORS as exc:
            print('sesion', i+1, 'FAIL', exc)
            continue
        total.update(coverage)
        ticks.extend(times)
        tr = rows[i]['truth']
        calls += tr['calls']
        cycles += tr['cycles']
        peak = max(peak, tr['peak'])
        print('sesion', i+1, 'validada', dict(coverage), 'llamadas ciclos pico',
              tr['calls'], tr['cycles'], tr['peak'], base.timing(times), 'excesos ciclos', dict(excess(times)))
    n = RESETS * host.SLOTS
    expected = Counter(TR1=RESETS*GROUPS*len(VERSIONS), pares=RESETS*len(FIRST),
                       Y1=2*n, SF5=n, SF6=n, PROBE=4*RESETS, dt=n-RESETS)
    valid = sum(arms is not None for arms in sessions)
    intact = valid == RESETS and total == expected
    print('cobertura validada', *(f'{k} {total[k]}/{v}' for k, v in expected.items()))
    print('llamadas ciclos pico', calls, cycles, peak, 'ciclos por llamada',
          number(Fraction(cycles, calls) if calls else None))
    print(base.timing(ticks), 'limite en ciclos', LIMIT, 'excesos ciclos y frecuencia', dict(excess(ticks)))
    print('Referencia interna condicionada a la decodificacion. No estima BER. Cruces dependientes.')
    print('B principal, A descriptivo. T11/D11 principal, otros balances secundarios.')
    orientation = report_signs(sessions)
    report_method(sessions, 0)
    scores = report_method(sessions, 1)
    positive = decision(scores, intact, orientation)
    within = sum(t <= LIMIT for t in ticks)
    on_time = within == len(ticks) == expected['dt']
    print('Integridad TRUTH', 'PASS' if intact else 'FAIL', f'{valid}/{RESETS}')
    print('Orientacion de directas verificadas', 'PASS' if orientation else 'FAIL')
    print('Contraste B rescatadas menos directas', 'PASS' if positive else 'FAIL', summary(scores))
    print('Objetivo 40 ms', 'PASS' if on_time else 'FAIL', 'dentro del limite',
          f"{within}/{expected['dt']}", 'medidos', len(ticks), 'excesos', len(ticks)-within)
    return positive and on_time


def self_test():
    """Casos locales en memoria sin acceso a imagen, archivos ni dispositivos."""
    def sample(kind, err, t, d, group=1, zero=0, rot=6):
        return Reading(kind, (group,), (t, d) * 3, 12, err, zero, rot)

    direct = sample('directa', 1, 7, 3)
    rescued = sample('rescatada', 4, 9, 7)
    empty = sample('directa', 0, 7, 2, zero=12, rot=0)
    require(empty.rate is None and contrast([empty, rescued])[:3] == (1, 0, None), 'sin signos')
    require(contrast([])[:3] == (0, 0, None), 'sin comparables')
    require(oriented([empty, direct]) and not oriented([empty]), 'orientacion sin signos')
    require(not oriented([sample('directa', 6, 0, 1, rot=7)])
            and not oriented([sample('directa', 1, 0, 1, rot=1)]), 'empate de orientacion')
    for x, expected in [(rescued, 'data'), (sample('rescatada', 3, 1, 1), 'pilot'),
                        (sample('rescatada', 4, 5, 4), 'both'), (sample('rescatada', 0, 5, 4), 'neither'),
                        (sample('rescatada', 1, 4, 1), 'tie'), (sample('rescatada', 3, 7, 2), 'tie'),
                        (sample('rescatada', 4, 1, 3), 'tie')]:
        require(category(x, direct, 0) == category(direct, x, 0) == expected, 'clase de cruce')

    # El primer estrato tiene dos cruces, uno empatado. El segundo tiene solo un cruce.
    cases = [direct, rescued, sample('rescatada', 1, 8, 2),
             sample('directa', 1, 5, 7, 2), sample('rescatada', 1, 2, 2, 2, zero=6)]
    mixed, usable, delta, balances = contrast(cases)
    require((mixed, usable, delta) == (2, 2, Fraction(5, 48)), 'ponderacion de e')
    require(all(c == Counter(data=1, pilot=1, tie=1) and score == Fraction(-1, 4)
                for c, score in balances.values()), 'ponderacion de cruces')
    scores = [Fraction(1, 4)] * 7
    require(decision(scores + [0], True, True) and not decision(scores + [None], True, True)
            and not decision(scores + [Fraction(-7, 4)], True, True)
            and not decision(scores[:-1] + [0, 0], True, True)
            and not decision(scores + [0], False, True) and not decision(scores + [0], True, False),
            'criterio principal')
    require(excess([LIMIT-1, LIMIT, LIMIT+1]) == Counter({1: 1}), 'limite de ciclos')

    p = dict(grant=1, veto=0, phase=0, rv=0, crc=0)
    j = dict(trust=1, accepted=0)
    k = dict(used=0, accepted=1)
    row = dict(mode=2, join=[j, k], ph=[p, dict(step=2, dt=LIMIT, phase=4, rv=3)],
               qual=[dict(k=320), dict(k=320)])
    require(classify(row, 0) == 'sin_referencia', 'segunda sola')
    k['used'] = 1
    require(classify(row, 0) == 'rescatada', 'suma efectiva')
    row['qual'][1]['k'] += 8
    try:
        classify(row, 0)
    except ValueError:
        pass
    else:
        raise ValueError('suma con K distinto')
    k['used'] = 0
    p['crc'] = j['accepted'] = 1
    require(classify(row, 0) == 'directa', 'prioridad de la primera')
    j['accepted'] = j['trust'] = p['grant'] = p['crc'] = 0
    require(classify(row, 0) == 'sin_confianza', 'primera no asignada')
    print('Pruebas de metricas en memoria PASS')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('truth_metrics.py truth.json | --self-test')
    if sys.argv[1] == '--self-test':
        self_test()
        sys.exit(0)
    try:
        payload = json.loads(Path(sys.argv[1]).read_text(encoding='utf8'), object_pairs_hook=unique_fields)
        sys.exit(0 if audit(payload) else 2)
    except (OSError, *ERRORS) as exc:
        print('Integridad TRUTH FAIL', exc)
        print('Orientacion N/D. Contraste B N/D. Objetivo 40 ms N/D.')
        sys.exit(2)
