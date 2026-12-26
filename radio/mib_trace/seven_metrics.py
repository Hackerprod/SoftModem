# SPDX-License-Identifier: AGPL-3.0-or-later
"""Resume recepcion, seguimiento y decodificacion SEVEN sin mezclar denominadores."""
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path
import sys

import seven_scope as gate
import seven_wire as wire
from margin_host import require


def _median(values):
    """Calcula mediana exacta, incluida la ponderacion racional de L."""
    if not values:
        return 'N/D'
    ordered = sorted(values)
    count = len(ordered)
    value = ordered[count // 2] if count % 2 else (ordered[count // 2 - 1] + ordered[count // 2]) / 2
    return f'{float(value) / 10000:.5f}'


def _outcome(arm):
    """Clasifica por el resultado original sin convertir ausencia en fallo de decodificacion."""
    return 'acierto' if arm.accepted else 'agotamiento' if arm.grant else 'ausencia'


def _veto_category(reason, status=None):
    """Reduce incidencias a categorias de diagnostico conocidas sin volcar texto libre."""
    status_value = status.lower() if type(status) is str else ''
    if status_value == 'malformed probe counters':
        return 'contadores PROBE malformados'
    value = str(reason).lower()
    if value == 'sin iniciar':
        return 'sin iniciar'
    if 'reinicio incompleto' in value:
        return 'reinicio incompleto'
    if 'sha256' in value or 'imagen' in value or 'binario' in value:
        return 'integridad de imagen'
    if 'historial' in value or 'barrido' in value or 'reutiliz' in value:
        return 'historial o reutilizacion'
    if 'c1' in value or 'calibracion' in value or 'ph' in value:
        return 'calibracion o C1'
    if 'f1' in value or 'decod' in value:
        return 'F1 o decodificacion'
    if 'y1' in value or 'transport' in value or 'cierre' in value:
        return 'transporte o cierre'
    if 'mask' in value or 'asignacion' in value or 'geometr' in value:
        return 'asignacion o geometria'
    return 'otro veto validado'


def _load(path):
    """Lee control o series con todos los vetos y conserva cada intento original."""
    path = Path(path)
    if path.name == gate.SERIES[1]:
        return gate.evaluate(path)[0], gate.SERIES
    data, invalid = gate.read_series(path)
    return ((data, invalid),), (path.name,)


def _session(label, row, invalid):
    """Publica 96 observaciones y particiona las identidades de las comparaciones."""
    if row is None:
        print('SEVEN', label, 'intento', 'NO INICIADO', 'adquisicion N/D',
              'seguimiento N/D', 'decodificacion N/D')
        return None
    if invalid is not None:
        status = row.get('status') if isinstance(row, dict) else None
        print('SEVEN', label, 'intento', 'VETADO categoria', _veto_category(invalid, status),
              'adquisicion N/D', 'seguimiento N/D', 'decodificacion N/D')
        return None
    observations = wire._unpack_c1(row)
    pairs = wire.unpack(row)
    require(len(observations) == len(pairs) == gate.SLOTS-gate.CALIBRATION == 96,
            'cobertura SEVEN incompleta')
    states = Counter(wire.witness(row, x.i) for x in observations)
    totals = Counter()
    matrices = {'comparaciones': Counter(), 'identidades': Counter()}
    phase_matrices = defaultdict(Counter)
    changes = Counter()
    profiles = defaultdict(list)
    phase_counts = Counter()
    phases = defaultdict(set)
    for x, pair in zip(observations, pairs, strict=True):
        cohort = 'identidades' if x.identity else 'comparaciones'
        phases[cohort].add(x.a.phase)
        changes[cohort] += wire.witness(row, x.i) == 3
        outcome = x.outcome
        matrices[cohort][outcome] += 1
        phase_matrices[(cohort, x.a.phase)][outcome] += 1
        for side, arm, measurement in zip(('A', 'B'), (x.a, x.b), pair, strict=True):
            result = _outcome(arm)
            totals[(side, result)] += 1
            phase_counts[(cohort, side, arm.phase, result)] += 1
            if arm.grant:
                weight = arm.n0 + arm.n1
                loss = Fraction(arm.n0 * arm.d0 + arm.n1 * arm.d1, weight)
                profiles[(cohort, side, arm.phase, result, 'T11')].append(arm.t11)
                profiles[(cohort, side, arm.phase, result, 'D11')].append(arm.d11)
                profiles[(cohort, side, arm.phase, result, 'L')].append(loss)
        if cohort == 'comparaciones':
            totals[('comparaciones', 'n')] += 1
            totals[('comparaciones', 'saldo')] += int(x.b.accepted) - int(x.a.accepted)
    require(matrices['comparaciones'].total() == 80 and matrices['identidades'].total() == 16
            and sum(states.values()) == 96, 'particion conjunta SEVEN incorrecta')
    print('SEVEN', label, 'intento VALIDADO', 'observaciones conjuntas', 96,
          'identidades', 16, 'comparaciones', 80,
          'asignaciones A/B', totals[('A', 'acierto')]+totals[('A', 'agotamiento')], '/',
          totals[('B', 'acierto')]+totals[('B', 'agotamiento')],
          'aciertos A/B', totals[('A', 'acierto')], '/', totals[('B', 'acierto')],
          'agotamientos A/B', totals[('A', 'agotamiento')], '/', totals[('B', 'agotamiento')],
          'ausencias A/B', totals[('A', 'ausencia')], '/', totals[('B', 'ausencia')],
          'saldo comparaciones B-A', totals[('comparaciones', 'saldo')],
          'testigos 0/1/2/3', *(states[k] for k in range(4)))
    joint_matrix = matrices['comparaciones'] + matrices['identidades']
    print('SEVEN matriz conjunta', label, joint_matrix.total(),
          '11/10/01/00', *(joint_matrix[code] for code in ('11', '10', '01', '00')))
    for cohort in ('comparaciones', 'identidades'):
        print('SEVEN matriz', label, cohort, matrices[cohort].total(),
              '11/10/01/00', *(matrices[cohort][code] for code in ('11', '10', '01', '00')),
              'estado3', changes[cohort])
    for side in ('A', 'B'):
        assigned = totals[(side, 'acierto')] + totals[(side, 'agotamiento')]
        print('SEVEN denominadores', label, side,
              'adquisicion_asignacion', f'{assigned}/96',
              'seguimiento', 'N/D no medido',
              'decodificacion', f'{totals[(side, "acierto")]}/{assigned}',
              'agotamientos tras asignacion', totals[(side, 'agotamiento')])
    for cohort in ('comparaciones', 'identidades'):
        for phase in sorted(phases[cohort]):
            phase_matrix = phase_matrices[(cohort, phase)]
            print('SEVEN matriz fase', label, cohort, f'F{phase}', phase_matrix.total(),
                  '11/10/01/00', *(phase_matrix[code] for code in ('11', '10', '01', '00')))
            for side in ('A', 'B'):
                counts = [phase_counts[(cohort, side, phase, result)]
                          for result in ('acierto', 'agotamiento', 'ausencia')]
                values = [profiles.get((cohort, side, phase, result, metric), [])
                          for result in ('acierto', 'agotamiento') for metric in ('T11', 'D11', 'L')]
                print('SEVEN fase', label, cohort, f'F{phase}', side,
                      'acierto/agotamiento/ausencia', *counts,
                      'medianas T11,D11,L por acierto y agotamiento',
                      *(_median(group) for group in values))
    return dict(label=label, row=row, observations=observations, states=states,
                matrix=matrices, balance=totals[('comparaciones', 'saldo')],
                comparisons=totals[('comparaciones', 'n')])


def report(path):
    """Lista todos los intentos y aplica por separado repetibilidad y magnitud."""
    try:
        path = Path(path)
        inputs = _load(path)
        valid = []
        scheduled = 0
        started = 0
        for name, (data, invalid) in zip(inputs[1], inputs[0], strict=True):
            print('SEVEN archivo', name, 'imagen SHA256', data['sha256'])
            expected = len(gate.OUTPUTS[name])
            scheduled += expected
            require(len(data['sessions']) <= expected, 'intentos SEVEN fuera de calendario')
            started += len(data['sessions'])
            for index in range(expected):
                row = data['sessions'][index] if index < len(data['sessions']) else None
                item = _session(f'{Path(name).stem}/S{index+1}', row, invalid.get(index, 'sin iniciar')
                                if row is None else invalid.get(index))
                if item is not None:
                    valid.append(item)
        if path.name == gate.CONTROL:
            print('SEVEN control tecnico excluido', 'programados', scheduled,
                  'iniciados', started, 'admitidos', len(valid),
                  'intentos; no se suma a las series')
            required = len(gate.OUTPUTS[gate.CONTROL])
            invalid = inputs[0][0][1]
            passed = scheduled == required and started == required and len(valid) == required and not invalid
            print('SEVEN control', 'PASS' if passed else 'FAIL',
                  'validos', f'{len(valid)}/{required}')
            return passed
        joint = path.name == gate.SERIES[1]
        series_valid = joint and scheduled == started == len(valid) == 8
        comparisons = sum(item['comparisons'] for item in valid)
        balance = sum(item['balance'] for item in valid)
        direction = (balance > 0) - (balance < 0)
        session_signs = [((item['balance'] > 0) - (item['balance'] < 0)) for item in valid]
        support = sum(sign == direction and sign != 0 for sign in session_signs) if direction else 0
        blocks = {Path(name).stem: [x for x in valid if x['label'].startswith(Path(name).stem + '/')]
                  for name in gate.SERIES}
        block_pass = all(sum(x['balance'] for x in rows) * direction > 0 for rows in blocks.values())
        mode_pass = all(sum(x['balance'] for x in valid if x['row']['mode'] == mode) * direction > 0
                        for mode in (2, 3)) if direction else False
        cross_pass = True
        for block in blocks.values():
            by_session = {int(x['label'].rsplit('/S', 1)[1]) - 1: x for x in block}
            for left, right in ((0, 2), (1, 3)):
                first, second = by_session.get(left), by_session.get(right)
                if first is not None and second is not None:
                    cross_pass &= (first['balance'] + second['balance']) * direction > 0
        order_balances = Counter()
        phase_balances = Counter()
        for item in valid:
            for x in item['observations']:
                if x.identity:
                    continue
                order_balances[x.b_first] += int(x.b.accepted) - int(x.a.accepted)
                phase_balances[x.a.phase] += int(x.b.accepted) - int(x.a.accepted)
        order_pass = all(order_balances[order] * direction > 0 for order in (False, True)) if direction else False
        phase_pass = all(phase_balances[phase] * direction > 0 for phase in (0, 2, 4, 6)) if direction else False
        direction_pass = (series_valid and direction != 0 and support >= 5 and block_pass and
                          mode_pass and cross_pass and order_pass and phase_pass)
        magnitude_pass = series_valid and comparisons == 640 and abs(balance) >= 67
        target = 8 if joint else len(gate.OUTPUTS[path.name])
        print('SEVEN cobertura', 'programados', f'{scheduled}/{target}',
              'iniciados', f'{started}/{target}', 'admitidos', f'{len(valid)}/{target}',
              'comparaciones', f'{comparisons}/640', 'saldo B-A', balance,
              'apoyo de signo', f'{support}/8', 'bloques', block_pass,
              'modos', mode_pass, 'cruces', cross_pass, 'ordenes', order_pass,
              'fases', phase_pass)
        print('SEVEN direccion', 'PASS' if direction_pass else 'FAIL',
              'magnitud', 'PASS' if magnitude_pass else 'FAIL', 'umbral', '67/640')
        if not joint:
            print('SEVEN contraste conjunto requiere', gate.SERIES[1],
                  'con ambos bloques completos (8/8).')
        print('SEVEN limites: el analisis es descriptivo si un intento fue vetado; '
              'adquisicion, seguimiento y decodificacion mantienen denominadores separados.')
        return direction_pass and magnitude_pass
    except (OSError, RecursionError, ValueError, KeyError, TypeError, IndexError):
        print('Auditoria SEVEN FAIL. Registro, imagen o antecedentes no verificables.')
        return False


def main(args):
    """Expone el analisis offline del control o de un bloque SEVEN."""
    if len(args) != 1:
        print('--self-test | sevencheck.json | seven_a.json | seven_b.json', file=sys.stderr)
        return 2
    if args[0] == '--self-test':
        return 0 if self_test() else 2
    return 0 if report(args[0]) else 2


def self_test():
    """Corre pruebas de lector y metricas SEVEN en memoria."""
    import unittest
    import seven_reader_test
    import seven_metrics_test
    suite = unittest.TestSuite()
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(seven_reader_test))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(seven_metrics_test))
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
