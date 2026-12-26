# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrasta medidas PRISM dentro de estratos observables por sesion."""
from collections import defaultdict
from pathlib import Path
import statistics
import sys

import coast_wire
import prism_scope as gate
import prism_wire
from margin_host import require
from truth_metrics import ERRORS

ARMS = ('a', 'b')
MASKS = ('vacia', 'multiple', 'unica_coincidente', 'unica_discrepante')
MEASURES = ('c', 'd', 'merit', 'margin')
DATA = ('t11', 'lower')
OUTCOMES = ('11', '10', '01', '00')
SCALE = coast_wire.SCALE


def mask_class(mask, cfi):
    """Clasifica una ausencia segun su mascara y el CFI observado, sin inferir asignacion."""
    if mask == 0:
        return 'vacia'
    if mask.bit_count() > 1:
        return 'multiple'
    return 'unica_coincidente' if mask == 1 << (cfi - 1) else 'unica_discrepante'


def _outcome(arm):
    """Conserva ausencia, agotamiento y aceptacion como estados distintos."""
    return 'acierto' if arm.accepted else 'agotamiento' if arm.grant else 'ausencia'


def _finite(measure, key):
    """Normaliza solo C/D; 127 queda ausente y merito/margen usan su escala propia."""
    value = getattr(measure, key)
    if key in ('c', 'd'):
        return None if value == 127 else value / 126
    return value / 10000


def _lower(arm):
    """Pondera la dispersion de datos por los componentes observados en ambas mitades."""
    require(arm.n0 > 0 and arm.n1 > 0, 'mitad de datos sin componentes')
    return (arm.n0 * arm.d0 + arm.n1 * arm.d1) / (arm.n0 + arm.n1) / SCALE


def attempts(session_name, row, observations=None, pairs=None):
    """Construye intentos por ruta desde lectores ya admitidos, sin descartar fallos."""
    observations = coast_wire.unpack(row) if observations is None else observations
    pairs = prism_wire.unpack(row) if pairs is None else pairs
    require(len(observations) == len(pairs) == gate.SLOTS - gate.CALIBRATION,
            'cantidad de intentos PRISM incompatible')
    result = []
    for obs, pair in zip(observations, pairs, strict=True):
        i = obs.i
        parity = row['span'][i]['parity']
        order = 'BA' if obs.b_first else 'AB'
        for arm_name, arm, measure in zip(ARMS, (obs.a, obs.b), pair, strict=True):
            outcome = _outcome(arm)
            absence = None if arm.grant else mask_class(arm.mask, measure.cfi)
            result.append({
                'session': session_name, 'i': i, 'arm': arm_name, 'identity': obs.identity,
                'phase': arm.phase, 'rv': arm.rv, 'order': order, 'parity': parity,
                'prefix': obs.lock, 'outcome': outcome, 'absence': absence,
                'geometry': arm.geometry if arm.grant else None, 'measure': measure,
                'data': {'t11': arm.t11 / SCALE, 'lower': _lower(arm)} if arm.grant else None,
                'observation': obs,
            })
    return tuple(result)


def _median(values):
    return statistics.median(values) if values else None


def _matched(rows, left_test, right_test, key_fn, value_fn):
    """Promedia diferencias de medianas por estrato comun con igual peso."""
    left, right = defaultdict(list), defaultdict(list)
    for row in rows:
        if left_test(row):
            value = value_fn(row)
            if value is not None:
                left[key_fn(row)].append(value)
        if right_test(row):
            value = value_fn(row)
            if value is not None:
                right[key_fn(row)].append(value)
    common = sorted(left.keys() & right.keys(), key=repr)
    deltas = [_median(left[key]) - _median(right[key]) for key in common]
    return {'left_n': sum(map(len, left.values())), 'right_n': sum(map(len, right.values())),
            'common': len(common), 'unmatched_left': sum(map(len, left.values())) - sum(len(left[k]) for k in common),
            'unmatched_right': sum(map(len, right.values())) - sum(len(right[k]) for k in common),
            'delta': (sum(deltas) / len(deltas)) if deltas else None}


def _stratum(row, prefix, assigned=False):
    """Usa calendario comun y agrega geometria/RV al contraste de agotamientos."""
    key = (row['phase'], row['order'], row['parity'])
    if assigned:
        key += (row['geometry'], row['rv'])
    if prefix:
        key += (row['prefix'],)
    return key


def _sign(value):
    return 1 if value > 0 else -1 if value < 0 else 0


def _agreement(signs):
    """Separa signos iguales, opuestos, con empate y medidas indefinidas."""
    if signs is None:
        return 3
    first, second = signs
    if first == 0 or second == 0:
        return 2
    return 0 if first == second else 1


def _pair_signs(rows):
    """Cuenta acuerdo de signos en cambios A/B sobre la misma captura y geometria doble."""
    counts = defaultdict(lambda: [0, 0, 0, 0])
    by_i = defaultdict(dict)
    for row in rows:
        by_i[(row['session'], row['i'])][row['arm']] = row
    for pair in by_i.values():
        if set(pair) != {'a', 'b'}:
            continue
        a, b = pair['a'], pair['b']
        if a['identity'] or not a['observation'].changed or not a['observation'].same_geometry:
            continue
        outcome = a['observation'].outcome
        values = []
        for metric, data_metric in (('c', 't11'), ('d', 'lower')):
            av, bv = _finite(a['measure'], metric), _finite(b['measure'], metric)
            if av is None or bv is None or a['data'] is None or b['data'] is None:
                values.append(None)
            else:
                values.append((_sign(bv-av), _sign(b['data'][data_metric]-a['data'][data_metric])))
        for index, signs in enumerate(values):
            if signs is None:
                bucket = _agreement(None)
            else:
                bucket = _agreement(signs)
            counts[('all', outcome, index)][bucket] += 1
            counts[(a['session'], outcome, index)][bucket] += 1
    return counts


def summarize_session(name, rows):
    """Imprime contrastes por brazo y sesion sin ponderar intentos entre sesiones."""
    summaries = {}
    for arm in ARMS:
        selected = [r for r in rows if r['arm'] == arm and not r['identity']]
        for prefix in (False, True):
            for miss in MASKS:
                print('PRISM piloto', name, arm.upper(), 'acierto-menos-mascara', miss,
                      'prefijo', 'si' if prefix else 'no', end=' ')
                for metric in MEASURES:
                    result = _matched(selected,
                        lambda r: r['outcome'] == 'acierto',
                        lambda r, m=miss: r['outcome'] == 'ausencia' and r['absence'] == m,
                        lambda r, p=prefix: _stratum(r, p),
                        lambda r, k=metric: _finite(r['measure'], k))
                    summaries[(arm, 'mask', miss, prefix, metric)] = result['delta']
                    print(metric, f"{result['delta']:.5f}" if result['delta'] is not None else 'N/D',
                          f"n={result['left_n']}/{result['right_n']}", f"estratos={result['common']}",
                          f"sin_par={result['unmatched_left']}/{result['unmatched_right']}", end='; ')
                print()
            for metric in (*MEASURES, *DATA):
                result = _matched(selected,
                    lambda r: r['outcome'] == 'acierto',
                    lambda r: r['outcome'] == 'agotamiento',
                    lambda r, p=prefix: _stratum(r, p, assigned=True),
                    (lambda r, k=metric: r['data'][k]) if metric in DATA else
                    (lambda r, k=metric: _finite(r['measure'], k)))
                summaries[(arm, 'exhausted', prefix, metric)] = result['delta']
                print('PRISM piloto', name, arm.upper(), 'acierto-agotamiento',
                      'prefijo', 'si' if prefix else 'no', metric,
                      f"{result['delta']:.5f}" if result['delta'] is not None else 'N/D',
                      f"n={result['left_n']}/{result['right_n']}", f"estratos={result['common']}",
                      f"sin_par={result['unmatched_left']}/{result['unmatched_right']}")
    return summaries


def report(path):
    """Lee solo bloques admitidos por PRISM y mantiene los vetos como fallos visibles."""
    path = Path(path)
    if path.name == gate.SERIES[1]:
        blocks, intact = gate.evaluate(path)
        names = gate.SERIES
    else:
        blocks = (gate.read_series(path),)
        names, intact = (path.name,), not blocks[0][1]
    technical = path.name == gate.CONTROL
    print('PRISM contraste de pilotos y distorsion; integridad', 'PASS' if intact else 'FAIL')
    print('C/D normalizados por 126; 127 se excluye solo en su medida; merito/margen por 10000.')
    if technical:
        print('CONTROL TECNICO PRISM: resultados aislados, excluidos de las muestras principales.')
    all_rows = []
    sessions = []
    summaries = defaultdict(list)
    for name, (data, invalid) in zip(names, blocks, strict=True):
        for index, row in enumerate(data['sessions']):
            label = (f'CONTROL tecnico excluido/{Path(name).stem}/S{index+1}' if technical
                     else f'{Path(name).stem}/S{index+1}')
            if index in invalid:
                print('PRISM sesion', label, 'vetada', invalid[index], 'intentos 0; no imputados')
                continue
            obs, pairs = coast_wire.unpack(row), prism_wire.unpack(row)
            values = attempts(label, row, obs, pairs)
            print('PRISM denominador', label, 'intentos', len(values), 'observaciones', len(obs),
                  'identidades', sum(r['identity'] for r in values)//2,
                  'C127', sum(r['measure'].c == 127 for r in values),
                  'D127', sum(r['measure'].d == 127 for r in values))
            session_summary = summarize_session(label, values)
            if not technical:
                for key, value in session_summary.items():
                    if value is not None:
                        summaries[key].append(value)
                all_rows.extend(values)
            sessions.append(values)
            if technical:
                for (session, outcome, index), counts in sorted(_pair_signs(values).items()):
                    if session == 'all':
                        continue
                    metric = ('C/T11', 'D/L')[index]
                    print('PRISM signos control excluido', session, outcome, metric,
                          'concordantes', counts[0], 'discordantes', counts[1],
                          'empate', counts[2], 'indefinido', counts[3])
    pair_counts = _pair_signs(all_rows) if not technical else {}
    for (session, outcome, index), counts in sorted(pair_counts.items()):
        metric = ('C/T11', 'D/L')[index]
        print('PRISM signos', session, outcome, metric,
              'concordantes', counts[0], 'discordantes', counts[1], 'empate', counts[2], 'indefinido', counts[3])
    for outcome in OUTCOMES if not technical else ():
        for index, metric in enumerate(('C/T11', 'D/L')):
            c = pair_counts.get(('all', outcome, index), [0, 0, 0, 0])
            print('PRISM signos total', outcome, metric, 'concordantes', c[0], 'discordantes', c[1],
                  'empate', c[2], 'indefinido', c[3])
    for key, values in sorted(summaries.items(), key=lambda item: repr(item[0])):
        arm, contrast, *parts = key
        print('PRISM media entre sesiones con igual peso', arm.upper(), contrast, *parts,
              f'{sum(values)/len(values):.5f}', 'sesiones comparables', len(values))
    print('PRISM resumen', 'sesiones admitidas', len(sessions), 'de', sum(len(b[0]['order']) for b in blocks),
          'integridad', 'PASS' if intact else 'FAIL',
          'control excluido' if technical else 'sin dictamen causal')
    return intact


def main(args):
    """Devuelve codigo distinto de cero si no se puede verificar la admision original."""
    if len(args) != 1:
        print('Uso: python -B pilot_prism_contrasts.py prismcheck.json | prism_b.json', file=sys.stderr)
        return 2
    try:
        return 0 if report(args[0]) else 2
    except (OSError, *ERRORS) as exc:
        print('PRISM contraste no verificable:', str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
