# SPDX-License-Identifier: AGPL-3.0-or-later
"""Describe una serie de SI publica ya registrada sin decidir la seleccion."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
import hashlib
from itertools import product
from pathlib import Path
import sys

import boundary_host as host
from boundary_metrics import load
from margin_host import require
import truth_metrics as truth


FIRST = ('directa', 'rescatada', 'sin_referencia')
SECOND = ('suma_ok', 'suma_fallo', 'sola_ok', 'sola_fallo')
CONTRASTS = (
    ('directa', 'fallida'),
    ('directa', 'rescatada'),
    ('directa', 'sin_referencia'),
    ('rescatada', 'sin_referencia'),
    ('rescatada', 'primera_suma_fallo'),
    ('suma_ok', 'suma_fallo'),
    ('sola_ok', 'sola_fallo'),
)
FIELDS = ('T11', 'D11', 'T23', 'D1', 'T01', 'D0', 'Z', 'G')
FLOW = ('previstas', 'sin_verificar', *FIRST, 'sin_confianza', 'no_segunda',
        'ninguna', 'pierde_tras_directa', 'pierde_tras_fallo', 'sola_tras_fallo',
        'sola_ok_tras_ausencia', *SECOND, 'crc1_fallo', 'final1_fallo', 'crc2_fallo',
        'final2_fallo')


@dataclass(frozen=True)
class Sample:
    """Una asignacion conserva los indicadores de su ruta antes de la posible suma."""
    label: tuple
    values: tuple
    zero: int
    bits: int


def sample(row, i):
    """Usa el giro original en mrad y todos los ceros SMT antes de recuperar la tasa."""
    p, q, m = (row[k][i] for k in ('ph', 'qual', 'smt'))
    require(row['join'][i]['trust'], 'medida sin asignacion')
    label = (row['index'], row['span'][i]['b'], p['phase'], p['rv'],
             q['rb'], q['nr'], q['k'], q['cfi'])
    _, actual, (bits, _, _) = truth.match(row, i)
    d0, d1, t01, t23, d11, _, _, angle, t11 = actual
    zero = m['zero']
    values = (t11, d11, t23, d1, t01, d0, Fraction(zero, bits), angle)
    return Sample(label, values, zero, bits)


def describe(row):
    """Clasifica ambas posiciones sin confundir una segunda sola con un rescate."""
    arms = [(Counter(), defaultdict(list)) for _ in 'AB']
    for i in truth.FIRST:
        first, second = row['join'][i:i+2]
        c, groups = arms[row['span'][i]['b']]
        kind = truth.classify(row, i)
        c['previstas'] += 1
        c[kind] += 1
        a, b = first['trust'], second['trust']
        c.update(no_segunda=1-b, ninguna=(1-a)*(1-b))
        if a:
            x = sample(row, i)
            groups[kind].append(x)
            if not first['accepted']:
                groups['fallida'].append(x)
                c['final1_fallo' if row['ph'][i]['crc'] else 'crc1_fallo'] += 1
            if not b:
                c['pierde_tras_directa' if first['accepted'] else 'pierde_tras_fallo'] += 1
        if b:
            used, ok = second['used'], second['accepted']
            name = ('suma' if used else 'sola') + ('_ok' if ok else '_fallo')
            c[name] += 1
            groups[name].append(sample(row, i+1))
            if not ok:
                c['final2_fallo' if row['ph'][i+1]['crc'] else 'crc2_fallo'] += 1
            if used and not ok:
                # Solo estas primeras permiten contrastar dos sumas realmente intentadas.
                require(a and kind == 'sin_referencia', 'suma fallida incoherente')
                groups['primera_suma_fallo'].append(x)
            if not used and a and not first['accepted']:
                c['sola_tras_fallo'] += 1
            if not used and not a and ok:
                c['sola_ok_tras_ausencia'] += 1
    for c, _ in arms:
        require(c['previstas'] == sum(c[k] for k in FIRST) + c['sin_confianza'] == truth.PLANNED
                and sum(c[k] for k in SECOND) + c['no_segunda'] == truth.PLANNED
                and c['no_segunda'] == c['ninguna'] + c['pierde_tras_directa'] + c['pierde_tras_fallo']
                and c['rescatada'] == c['suma_ok']
                and c['sin_referencia'] == c['pierde_tras_fallo'] + c['suma_fallo'] + c['sola_tras_fallo'],
                'desglose de parejas incoherente')
    return arms


def interval_detail(row, index, verified):
    """Informa PH aun si un paso irregular impide usar el reinicio para calidad."""
    ph = row.get('ph') if isinstance(row, dict) else None
    if not isinstance(ph, list):
        return
    label = 'validada' if verified else 'sin_verificar'
    for i, (prev, cur) in enumerate(zip(ph, ph[1:]), 1):
        if not all(isinstance(v, dict) for v in (prev, cur)):
            continue
        dt, step = cur.get('dt'), cur.get('step')
        if type(dt) is not int or type(step) is not int or (0 < dt <= truth.LIMIT and step == 2):
            continue
        a, b = prev.get('offset'), cur.get('offset')
        grid = dt+b-a if type(a) is type(b) is int else None
        print('anomalia', index+1, label, 'PH', i-1, i, 'pasos', step, 'dt', dt,
              'ms', f'{dt/truth.CYCLES_MS:.9f}', 'dt_menos_limite', dt-truth.LIMIT,
              'offset_anterior_actual', (a, b) if grid is not None else 'N/D',
              'malla', grid if grid is not None else 'N/D',
              'malla_ms', f'{grid/truth.CYCLES_MS:.9f}' if grid is not None else 'N/D')
    dual = row.get('dual')
    if isinstance(dual, dict) and all(type(dual.get(k)) is int for k in ('ready', 'worst')):
        print('DUAL', index+1, label, 'ready', f"{dual['ready']}/{max(len(ph)-1, 0)}",
              'worst_ciclos', dual['worst'], 'worst_us', f"{dual['worst']/truth.base.CPU_MHZ:.6f}")


def phase(index, second=False):
    """La fase programada y su RV describen el turno, incluso si falta asignacion."""
    p = 2 * (int(host.ORDER[index])-2) + 4 * second
    return f'{p}/RV{truth.RV[p]}'


def flow_report(sessions):
    """Mantiene las ausencias observadas separadas de las sesiones sin verificar."""
    print('Flujo por fase y RV previstas. Las ausencias no tienen RV medido.')
    print('sin_confianza cuenta primeras ausentes. no_segunda cuenta segundas ausentes. ninguna es su interseccion.')
    print('sesion brazo primera segunda', *FLOW)
    for arm, method in enumerate('AB'):
        phases = defaultdict(Counter)
        for i, session in enumerate(sessions):
            c = session[arm][0] if session else Counter(previstas=truth.PLANNED, sin_verificar=truth.PLANNED)
            key = phase(i), phase(i, True)
            phases[key].update(c)
            print(i+1, method, *key, *(c[k] for k in FLOW))
        for key, c in phases.items():
            print('fase', method, *key, *(c[k] for k in FLOW))
        total = sum(phases.values(), Counter())
        print('total', method, '-', '-', *(total[k] for k in FLOW))


def averages(rows):
    """Promedia las columnas con pesos iguales y mantiene las fracciones hasta imprimir."""
    return tuple(Fraction(sum(v), len(v)) for v in zip(*rows, strict=True)) if rows else ()


def values(row):
    """Muestra explicitamente si no habia lecturas o cruces para la media."""
    return ' '.join(truth.number(v) for v in row) if row else 'N/D'


def class_report(groups, method):
    """Distingue las tasas por lectura de los conteos de componentes cuantizadas."""
    print('Media por lectura. T y D en escala 10000. Z = SMT.zero / E. G = abs(QUAL.angle) en mrad.')
    print('sesion brazo fase/RV clase n ceros E', *FIELDS)
    for name in (*FIRST, 'primera_suma_fallo', *SECOND):
        scores = []
        for i, group in enumerate(groups):
            rows = group.get(name, ())
            score = averages([r.values for r in rows])
            if score:
                scores.append(score)
            print(i+1, method, phase(i, name in SECOND), name, len(rows),
                  sum(r.zero for r in rows), sum(r.bits for r in rows), values(score))
        print('media_sesiones', method, name, f'{len(scores)}/{len(groups)}', values(averages(scores)))


def contrasts(group, left, right):
    """Cruza X con Y solo dentro del estrato y calcula BALANCE con sus empates."""
    strata = defaultdict(lambda: ([], []))
    for side, name in enumerate((left, right)):
        for item in group.get(name, ()):
            strata[item.label][side].append(item.values)
    counts, results = Counter(estratos=len(strata)), []
    for x, y in strata.values():
        if not x or not y:
            counts.update(sin_X=len(x), sin_Y=len(y))
            continue
        counts.update(mixtos=1, X=len(x), Y=len(y), cruces=len(x)*len(y))
        diffs = [tuple(b-a for a, b in zip(first, second, strict=True))
                 for first, second in product(x, y)]
        balances = []
        for k, zone in truth.ZONES:
            # El nombre de la clase indica que medida favorece a X.
            c = Counter()
            for delta in diffs:
                t, d = delta[k:k+2]
                kind = 'tie'
                if t and d:
                    kind = ('neither', 'pilot', 'data', 'both')[int(t < 0) + 2 * int(d > 0)]
                c[kind] += 1
                c.update(empate_T=int(not t), empate_D=int(not d))
                if d > 0:
                    c.update(D_mayor=1, D_Z=int(delta[-2] > 0), D_G=int(delta[-1] > 0))
                if kind == 'data':
                    c.update(solo_D_Z=int(delta[-2] > 0), solo_D_G=int(delta[-1] > 0))
            counts.update({(zone, key): val for key, val in c.items()})
            balances.append(Fraction(c['data'] - c['pilot'], len(diffs)))
        for delta in diffs:
            z, g = delta[-2:]
            counts.update(Z_mayor=int(z > 0), empate_Z=int(not z),
                          G_mayor=int(g > 0), empate_G=int(not g))
        results.append(averages(diffs) + tuple(balances))
    return counts, averages(results)


def contrast_report(groups, method):
    """Informa cruces brutos y diferencias con el mismo peso por estrato y sesion."""
    keys = ('estratos', 'mixtos', 'X', 'Y', 'sin_X', 'sin_Y', 'cruces',
            'Z_mayor', 'empate_Z', 'G_mayor', 'empate_G')
    zones = ('ambos', 'solo_T', 'solo_D', 'ninguno', 'empate', 'empate_T', 'empate_D',
             'D_mayor', 'D_Z', 'D_G', 'solo_D_Z', 'solo_D_G')
    print('X e Y comparables. sin_X y sin_Y cuentan lecturas de cada clase sin contraparte.')
    print('fallida incluye rescatada y sin_referencia. primera_suma_fallo es un subconjunto de sin_referencia.')
    print('Cruces dependientes. Diferencias Y menos X. Z y G mayores en Y. Balance (solo_D - solo_T)/cruces.')
    print('Cada zona muestra', *zones, 'en ese orden. D_Z y D_G cuentan aumentos conjuntos en Y.')
    print('sesion brazo X Y sesiones_con_cruces', *keys, 'zonas', *(zone for _, zone in truth.ZONES),
          'diferencias', *FIELDS, 'balances')
    for left, right in CONTRASTS:
        rows = [contrasts(group, left, right) for group in groups]
        # La fase solo resume contrastes internos de cada reinicio. No genera cruces nuevos.
        phases = defaultdict(list)
        for i, row in enumerate(rows):
            phases[phase(i, left in SECOND)].append(row)
        blocks = [(i, [row]) for i, row in enumerate(rows, 1)] + list(phases.items()) + [('total', rows)]
        for name, block in blocks:
            scores = [score for _, score in block if score]
            c = sum((c for c, _ in block), Counter())
            details = []
            for _, zone in truth.ZONES:
                cols = (*truth.OUTCOMES, *zones[5:])
                details.append('/'.join(str(c[zone, k]) for k in cols))
            print(name, method, left, right, f'{len(scores)}/{len(block)}',
                  *(c[k] for k in keys), *details, values(averages(scores)))
        scores = [score for _, score in rows if score]
        print('comparables', method, left, right, f'{len(scores)}/{len(groups)}',
              'media8', values(averages(scores) if len(scores) == len(groups) else ()),
              'balances_positivos', *(sum(s[len(FIELDS)+k] > 0 for s in scores)
                                       for k in range(len(truth.ZONES))))


def report(path):
    """Verifica cada reinicio por separado y nunca mezcla los datos de dos series."""
    require(path.name in ('boundary.json', 'confirm.json'), 'serie no prevista')
    host.configure()
    data = load(path)
    require(data['order'] == host.ORDER and isinstance(data['sessions'], list)
            and len(data['sessions']) <= truth.RESETS, 'serie incorrecta')
    image = path.with_suffix('.bin')
    require(hashlib.sha256(image.read_bytes()).hexdigest() == data['sha256'].lower(), 'imagen incorrecta')
    print(path.name, 'Diagnostico descriptivo por serie. Sin seleccion. DUAL se refiere al reinicio.')
    sessions, seen, ticks = [None] * truth.RESETS, set(), []
    for i, row in enumerate(data['sessions']):
        try:
            host.audit_boundary(row)
            _, times, _ = truth.validate(row, i)
            sweep = tuple(row['transport']['packets'])
            require(sweep not in seen, 'barrido repetido')
            sessions[i] = describe(row)
            seen.add(sweep)
            ticks.extend(times)
            print('sesion', i+1, 'validada', truth.base.timing(times))
        except truth.ERRORS:
            print('sesion', i+1, 'registro no verificable')
        interval_detail(row, i, sessions[i] is not None)
    for i in range(len(data['sessions']), len(sessions)):
        print('sesion', i+1, 'sin iniciar')
    n = sum(s is not None for s in sessions)
    print('reinicios validos', f'{n}/{len(sessions)}', 'intervalos verificados',
          f'{len(ticks)}/{len(sessions)*(host.SLOTS-1)}', truth.base.timing(ticks))
    flow_report(sessions)
    for arm, method in enumerate('AB'):
        groups = [session[arm][1] if session else {} for session in sessions]
        class_report(groups, method)
        contrast_report(groups, method)
    return n == len(sessions)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('confirm_diagnostics.py boundary.json | confirm.json')
    try:
        sys.exit(0 if report(Path(sys.argv[1])) else 2)
    except (OSError, *truth.ERRORS):
        sys.exit('Serie no verificable. Revisar la imagen y el registro local.')
