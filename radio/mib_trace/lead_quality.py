# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrasta retrospectivamente calidad de pilotos y simbolos entre PH adyacentes."""
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import coast_wire
import tide_scope
import buoy_scope
import prism_scope
import seven_scope
import seven_wire
from margin_host import require
from twin_wire import EXHAUSTED

ROOT = Path(__file__).resolve().parent
FAMILIES = (
    ('TIDE', tide_scope, 'tide_b.json', ('tide_a.json', 'tide_b.json'), coast_wire.unpack),
    ('BUOY', buoy_scope, 'buoy_b.json', ('buoy_a.json', 'buoy_b.json'), coast_wire.unpack),
    ('PRISM', prism_scope, 'prism_b.json', ('prism_a.json', 'prism_b.json'), coast_wire.unpack),
)
BASE_METRICS = ('T01', 'T23', 'T11', 'D0', 'D1', 'D11', 'L', 'D0-D1', 'D0-D11')
METRICS = tuple(f'{metric}_{position}' for position in ('previo', 'actual') for metric in BASE_METRICS)
SCALE = 10000


def median(values):
    """Devuelve una mediana racional sin redondear datos de entrada."""
    ordered = sorted(values)
    require(bool(ordered), 'mediana vacia')
    mid = len(ordered) // 2
    return Fraction(ordered[mid], 1) if len(ordered) % 2 else Fraction(ordered[mid-1] + ordered[mid], 2)


def quality(arm):
    """Calcula L y las diferencias de dispersion desde los enteros por posicion."""
    require(arm.grant and arm.n0 > 0 and arm.n1 > 0, 'metrica sin asignacion')
    d0, d1, d11 = (Fraction(arm.d0, SCALE), Fraction(arm.d1, SCALE), Fraction(arm.d11, SCALE))
    lower = (arm.n0*d0 + arm.n1*d1) / (arm.n0 + arm.n1)
    return {
        'T01': Fraction(arm.t01, SCALE), 'T23': Fraction(arm.t23, SCALE),
        'T11': Fraction(arm.t11, SCALE), 'D0': d0, 'D1': d1, 'D11': d11,
        'L': lower, 'D0-D1': d0-d1, 'D0-D11': d0-d11,
    }


def common_strata(transitions):
    """Calcula fallos menos aciertos por estrato y da igual peso a cada estrato."""
    groups = defaultdict(lambda: {False: [], True: []})
    for item in transitions:
        groups[item['key']][item['hit']].append(item['delta'])
    common = {key: sides for key, sides in groups.items() if sides[False] and sides[True]}
    per_metric = {}
    for field in METRICS:
        contrasts = []
        for sides in common.values():
            failures = [x[field] for x in sides[False]]
            successes = [x[field] for x in sides[True]]
            contrasts.append(median(failures) - median(successes))
        per_metric[field] = sum(contrasts, Fraction(0)) / len(contrasts) if contrasts else None
    return len(groups), len(common), per_metric


def transition_rows(row, observations, route):
    """Forma solo transiciones PH consecutivas con ambas asignaciones de ruta."""
    results = []
    reasons = defaultdict(int)
    dt_values = []
    prior_hits = 0
    current_grants = 0
    exhausted_total = sum(not x.identity and getattr(x, route).grant
                          and not getattr(x, route).accepted for x in observations)
    require(len(observations) == len(row['ph']) - 8, 'longitud de observaciones COAST')
    by_i = {x.i: x for x in observations}
    for i in range(9, len(row['ph'])):
        prev, cur = by_i[i-1], by_i[i]
        p0, p1 = row['ph'][i-1], row['ph'][i]
        # dt es marca observada de placa; offset solo participa en el validador de rejilla.
        require(p0['i'] == i-1 and p1['i'] == i and p0['step'] == p1['step'] == 6,
                f'marcas PH o step incorrectos en PH{i}')
        require(type(p1['dt']) is int and p1['dt'] >= 0, f'dt de placa invalido en PH{i}')
        dt_values.append(p1['dt'])
        a0, a1 = getattr(prev, route), getattr(cur, route)
        if prev.identity or cur.identity:
            reasons['identidad adyacente'] += 1
            continue
        if not a0.accepted:
            reasons['sin acierto previo'] += 1
            continue
        prior_hits += 1
        if not a1.grant:
            reasons['sin asignacion actual'] += 1
            continue
        current_grants += 1
        m0, m1 = quality(a0), quality(a1)
        values = {f'{name}_previo': m0[name] for name in BASE_METRICS}
        values.update({f'{name}_actual': m1[name] for name in BASE_METRICS})
        delta = values
        key = (bool(prev.lock), bool(cur.lock), bool(prev.b_first), bool(cur.b_first),
               row['span'][i-1]['parity'], row['span'][i]['parity'],
               a0.geometry, a1.geometry)
        results.append({'key': key, 'hit': a1.accepted, 'delta': delta, 'i': i})
    return results, dict(reasons), dt_values, prior_hits, current_grants, exhausted_total


def session_report(name, index, row, observations, routes=('a', 'b')):
    """Resume embudo y contraste por reinicio sin combinar sesiones ni ramas."""
    output = {'name': f'{name}/S{index+1}', 'routes': {}}
    for route in routes:
        transitions, reasons, dt_values, prior_hits, current_grants, exhausted_total = transition_rows(row, observations, route)
        groups, common, differences = common_strata(transitions)
        outcomes = defaultdict(set)
        for item in transitions:
            outcomes[item['key']].add(item['hit'])
        common_keys = {key for key, values in outcomes.items() if values == {False, True}}
        common_rows = [item for item in transitions if item['key'] in common_keys]
        output['routes'][route.upper()] = {
            'fallos': exhausted_total,
            'perdida': reasons, 'con_acierto_previo': prior_hits,
            'con_asignacion_actual': current_grants,
            'fallos_con_acierto_previo': sum(not x['hit'] for x in transitions),
            'aciertos_con_acierto_previo': sum(x['hit'] for x in transitions),
            'comparables': len(common_rows), 'controles': sum(x['hit'] for x in common_rows),
            'agotamientos_comunes': sum(not x['hit'] for x in common_rows),
            'estratos': groups, 'estratos_comunes': common, 'diferencia_fallo_menos_acierto': differences,
            'dt_ciclos': (min(dt_values), max(dt_values)) if dt_values else None,
            'dt_segundos': (Fraction(min(dt_values), 240_000_000),
                            Fraction(max(dt_values), 240_000_000)) if dt_values else None,
        }
    return output


def collect_family(label, gate, target, names, unpacker):
    """Vuelve a ejecutar evaluate y conserva filas admitidas y vetos originales."""
    blocks, all_valid = gate.evaluate(ROOT / target)
    output = []
    for (data, invalid), filename in zip(blocks, names, strict=True):
        for index in range(len(data['order'])):
            if index in invalid:
                output.append({'name': f'{Path(filename).stem.upper()}/S{index+1}', 'admitido': False,
                               'motivo': reason_category(invalid[index])})
                continue
            row = data['sessions'][index]
            observations = unpacker(row)
            output.append({'admitido': True, **session_report(Path(filename).stem.upper(), index, row, observations)})
    return output, all_valid


def collect_seven_control():
    """Audita una unica serie A de SEVEN como control exploratorio separado."""
    data, invalid = seven_scope.read_series(ROOT / seven_scope.CONTROL)
    require(set(invalid) == {0} and len(data['sessions']) == 2,
            'el control C2 de SEVEN no conserva el veto esperado')
    output = []
    for index in range(len(data['order'])):
        if index in invalid:
            output.append({'name': f'SEVEN-C2-A/S{index+1}', 'admitido': False,
                           'motivo': reason_category(invalid[index])})
            continue
        row = data['sessions'][index]
        observations = seven_wire._unpack_c1(row)
        output.append({'admitido': True, **session_report('SEVEN-C2-A', index, row, observations, ('a',))})
    return output


def fmt(value):
    """Presenta fracciones exactas con cinco decimales solo en la salida."""
    return 'NA' if value is None else f'{float(value):+.5f}'


def reason_category(reason):
    """Reduce vetos a categorias esperadas sin imprimir datos del registro."""
    return reason if reason in ('reinicio incompleto', 'sin iniciar') else 'veto de validacion'


def main():
    """Imprime Markdown sin datos de captura, con cada reinicio y sus motivos."""
    print('# LEAD: calidad en transiciones PH adyacentes')
    print('\nDenominador previsto: 24 reinicios x 80 posiciones de comparacion por reinicio; '
          'TIDE, BUOY y PRISM se revalidan con sus evaluate y coast_wire.unpack. '
          'SEVEN-C2-A es un control exploratorio separado. dt es la marca de placa PH[i].dt, '
          'mostrada tambien como dt/240 MHz; step=6 se exige en PH consecutivos. '
          'Por posicion se calcula L y D0-D1/D0-D11 antes de resumir. En estratos comunes, '
          'cada metrica previa y actual se resume como mediana acierto->agotamiento menos '
          'mediana acierto->acierto; luego los estratos pesan igual.')
    rows = []
    for args in FAMILIES:
        block, _ = collect_family(*args)
        rows.extend(block)
    rows.extend(collect_seven_control())
    headers = ('Sesion', 'Admision', 'Ruta', 'Agotamientos total/80', 'Perdida',
               'PH previo acertado', 'Asignacion actual', 'Agotamientos tras acierto',
               'Aciertos tras acierto', 'Comparables comunes', 'Controles comunes',
               'Agotamientos comunes', 'Estratos', 'Comunes', 'dt ciclos min..max',
               'dt/240 MHz s min..max', *METRICS)
    print('\n|' + '|'.join(f' {field} ' for field in headers) + '|')
    print('|' + '|'.join('---' for _ in headers) + '|')
    for item in rows:
        if not item['admitido']:
            values = (item['name'], 'no', '-', '-', item['motivo'], *('-' for _ in range(len(headers)-5)))
            print('|' + '|'.join(f' {value} ' for value in values) + '|')
            continue
        for route, result in item['routes'].items():
            dt = result['dt_ciclos']
            dt_text = 'NA' if dt is None else f'{dt[0]}..{dt[1]}'
            seconds = result['dt_segundos']
            seconds_text = 'NA' if seconds is None else f'{float(seconds[0]):.9f}..{float(seconds[1]):.9f}'
            lost = ', '.join(f'{k}: {v}' for k, v in sorted(result['perdida'].items())) or '-'
            vals = ' | '.join(fmt(result['diferencia_fallo_menos_acierto'][m]) for m in METRICS)
            values = (item['name'], 'si', route, f"{result['fallos']}/80", lost,
                      result['con_acierto_previo'], result['con_asignacion_actual'],
                      result['fallos_con_acierto_previo'], result['aciertos_con_acierto_previo'],
                      result['comparables'], result['controles'], result['agotamientos_comunes'],
                      result['estratos'], result['estratos_comunes'], dt_text, seconds_text,
                      *(fmt(result['diferencia_fallo_menos_acierto'][m]) for m in METRICS))
            print('|' + '|'.join(f' {value} ' for value in values) + '|')


if __name__ == '__main__':
    main()
