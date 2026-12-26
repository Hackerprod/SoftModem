# SPDX-License-Identifier: AGPL-3.0-or-later
"""Resume admision, continuidad no medida y decodificacion EARLY."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys
from unittest.mock import patch

import early_scope as gate
import early_wire as wire
from margin_host import require


def _accepted(arm):
    """Separa presencia de asignacion de aceptacion estricta del mensaje."""
    return bool(arm.grant), bool(arm.accepted)


def _summary(observations, quality):
    """Separa cohortes y resume solo metricas asignadas, sin sentinelas."""
    cohorts = {name: Counter() for name in ('identidades', 'contrastes')}
    groups = {index: {key: [] for key in ('DeA', 'DeB', 'Dm', 'I04')} for index in range(16)}
    totals = Counter()
    for index, (observation, packed) in enumerate(zip(observations, quality, strict=True)):
        cohort = 'identidades' if observation.identity else 'contrastes'
        cohorts[cohort]['n'] += 1
        pair = f'{int(observation.a.accepted)}{int(observation.b.accepted)}'
        cohorts[cohort][pair] += 1
        for side, arm in zip(('A', 'B'), (observation.a, observation.b), strict=True):
            totals[(side, 'asignacion')] += int(arm.grant)
            totals[(side, 'decodificacion')] += int(arm.accepted)
            totals[(side, 'agotamiento')] += int(arm.grant and not arm.accepted)
            totals[(side, 'ausencia')] += int(not arm.grant)
        fields = packed[1]
        if observation.a.grant:
            for key, value in zip(('DeA', 'DeB', 'Dm', 'I04'), fields, strict=True):
                if value != 4095:
                    groups[index // 6][key].append(value)
    require(cohorts['identidades']['n'] == 16 and cohorts['contrastes']['n'] == 80,
            'particion EARLY no es 16/80')
    medians = {group: {key: median(values) if values else None for key, values in fields.items()}
               for group, fields in groups.items()}
    return cohorts, totals, medians


def _session(label, row, veto):
    """Imprime un reinicio con asignacion, cohortes y calidad por grupo."""
    if row is None:
        print('EARLY', label, 'NO INICIADO', 'asignacion N/D', 'seguimiento N/D',
              'decodificacion N/D', 'veto sin iniciar')
        return None
    if veto is not None:
        print('EARLY', label, 'VETADO', 'asignacion N/D', 'seguimiento N/D',
              'decodificacion N/D', 'veto validado')
        return None
    observations = wire._c1_packets(row)
    import seven_wire
    with patch('coast_wire.VERSIONS', wire.C1_VERSIONS):
        decoded = seven_wire._unpack_c1(row, observations)
    quality = wire.unpack(row)
    require(len(decoded) == len(quality) == 96, 'sesion EARLY incompleta')
    cohorts, counts, medians = _summary(decoded, quality)
    print('EARLY', label, 'VALIDADO', 'total', 96,
          'identidades', cohorts['identidades']['n'],
          'matriz11/10/01/00', *(cohorts['identidades'][key] for key in ('11', '10', '01', '00')),
          'contrastes', cohorts['contrastes']['n'],
          'matriz11/10/01/00', *(cohorts['contrastes'][key] for key in ('11', '10', '01', '00')))
    for side in ('A', 'B'):
        print('EARLY denominadores', label, side,
              'asignacion', f"{counts[side, 'asignacion']}/96",
              'seguimiento', 'N/D no medido',
              'decodificacion', f"{counts[side, 'decodificacion']}/{counts[side, 'asignacion']}",
              'agotamiento', counts[side, 'agotamiento'], 'ausencia', counts[side, 'ausencia'])
    for group, fields in medians.items():
        print('EARLY calidad', label, f'F1G{group}',
              *(f'{key}={value if value is not None else "N/D"}' for key, value in fields.items()))
    balance = sum(int(observation.b.accepted) - int(observation.a.accepted)
                  for observation in decoded if not observation.identity)
    return {'label': label, 'row': row, 'observations': decoded,
            'quality': quality, 'counts': counts, 'cohorts': cohorts,
            'balance': balance,
            'comparisons': sum(not observation.identity for observation in decoded)}


def report(path):
    """Lista todos los intentos, conserva vetos y aplica el gate tecnico 2/2."""
    try:
        path = Path(path)
        if path.name == gate.SERIES[1]:
            inputs = gate.evaluate(path)[0]
            names = gate.SERIES
        else:
            inputs = (gate.read_series(path),)
            names = (path.name,)
        admitted = []
        scheduled = started = 0
        for name, (data, invalid) in zip(names, inputs, strict=True):
            expected = len(gate.OUTPUTS[name])
            scheduled += expected
            started += len(data['sessions'])
            print('EARLY archivo', name, 'programados', expected,
                  'iniciados', len(data['sessions']))
            for index in range(expected):
                row = data['sessions'][index] if index < len(data['sessions']) else None
                item = _session(f'{Path(name).stem}/S{index + 1}', row,
                                invalid.get(index, 'sin iniciar') if row is None else invalid.get(index))
                if item is not None:
                    admitted.append(item)
        if path.name == gate.CONTROL:
            passed = scheduled == started == len(admitted) == 2
            print('EARLY control', 'PASS' if passed else 'FAIL', 'validos', f'{len(admitted)}/2')
            return passed
        complete = path.name == gate.SERIES[1] and scheduled == started == len(admitted) == 8
        comparisons = sum(item['comparisons'] for item in admitted)
        balance = sum(item['balance'] for item in admitted)
        direction = (balance > 0) - (balance < 0)
        signs = [((item['balance'] > 0) - (item['balance'] < 0)) for item in admitted]
        support = sum(sign == direction and sign != 0 for sign in signs) if direction else 0
        block_items = {name: [item for item in admitted
                              if item['label'].startswith(Path(name).stem + '/')]
                       for name in gate.SERIES}
        block_pass = all(sum(item['balance'] for item in rows) * direction > 0
                         for rows in block_items.values()) if direction else False
        mode_pass = all(sum(item['balance'] for item in admitted if item['row']['mode'] == mode) *
                        direction > 0 for mode in (2, 3)) if direction else False
        cross_pass = True
        for rows in block_items.values():
            by_index = {int(item['label'].rsplit('/S', 1)[1]) - 1: item for item in rows}
            for left, right in ((0, 2), (1, 3)):
                if left in by_index and right in by_index:
                    cross_pass &= (by_index[left]['balance'] + by_index[right]['balance']) * direction > 0
                else:
                    cross_pass = False
        order_balance = Counter()
        phase_balance = Counter()
        for item in admitted:
            for observation in item['observations']:
                if observation.identity:
                    continue
                order_balance[observation.b_first] += int(observation.b.accepted) - int(observation.a.accepted)
                phase_balance[observation.a.phase] += int(observation.b.accepted) - int(observation.a.accepted)
        order_pass = all(order_balance[order] * direction > 0 for order in (False, True)) if direction else False
        phase_pass = all(phase_balance[phase] * direction > 0 for phase in (0, 2, 4, 6)) if direction else False
        magnitude = complete and comparisons == 640 and abs(balance) >= 67
        repeat = (complete and direction != 0 and support >= 5 and block_pass and mode_pass and
                  cross_pass and order_pass and phase_pass)
        print('EARLY total', 'programados', scheduled, 'iniciados', started,
              'admitidos', len(admitted), 'comparaciones', f'{comparisons}/640',
              'saldo B-A', balance, 'apoyo de signo', f'{support}/8',
              'bloques', block_pass, 'modos', mode_pass, 'cruces', cross_pass,
              'ordenes', order_pass, 'fases', phase_pass)
        print('EARLY repetibilidad', 'PASS' if repeat else 'FAIL',
              'magnitud', 'PASS' if magnitude else 'FAIL', 'umbral', '67/640')
        if path.name != gate.SERIES[1]:
            print('EARLY decision final N/D requiere ambos bloques A y B completos')
            return False
        return repeat and magnitude
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        print('Auditoria EARLY FAIL. Registro, historial o controles no verificables.')
        return False


def self_test():
    """Ejecuta pruebas de archivo y de memoria del contrato EARLY."""
    import unittest
    import early_reader_test
    import early_metrics_test
    suite = unittest.TestSuite()
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(early_reader_test))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(early_metrics_test))
    return unittest.TextTestRunner().run(suite).wasSuccessful()


def main(args):
    """Devuelve cero solo para dos controles tecnicos EARLY admisibles."""
    if len(args) != 1:
        print('--self-test | earlycheck.json | early_a.json | early_b.json', file=sys.stderr)
        return 2
    if args[0] == '--self-test':
        return 0 if self_test() else 2
    passed = report(args[0])
    return 0 if passed else 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
