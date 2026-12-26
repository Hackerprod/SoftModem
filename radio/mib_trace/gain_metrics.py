# SPDX-License-Identifier: AGPL-3.0-or-later
"""Separa integridad, calendario y seleccion de W en los dos bloques GAIN."""
from collections import Counter
from pathlib import Path
import sys
from typing import NamedTuple

import angle_host
import angle_metrics as archive
from boundary_metrics import load as read_json
import confirmhold_metrics as hold
from confirmhold_metrics import result
import gain_host as host
from gain_host import CALIBRATION, CONTROL, INVERSIONS, ORDER, PAIRS, SERIES, SLOTS
from gain_wire import weighted
from margin_host import require
from solo_metrics import scheduled
from truth_metrics import ERRORS, LIMIT

PER_ARM = PAIRS // 2
RESETS = len(SERIES) * len(ORDER)
TOTAL = PER_ARM * RESETS
MIN_GAIN = 20
MIN_POSITIVE = 5
ENDPOINTS = ('primera', 'pareja')
TIMING = 'cadencia superior a 40 ms'
CALENDAR = 'calendario distinto de dos pasos positivos'


def history(path):
    """Amplia los trece archivos de ANGLE con sus diez reinicios, incluidos los vetados."""
    seen = archive.history(path)
    for name, order in angle_host.OUTPUTS.items():
        data = read_json(Path(path).with_name(name))
        require(isinstance(data, dict) and data.get('order') == order
                and isinstance(data.get('sessions'), list) and len(data['sessions']) == len(order),
                f'historico incompleto en {name}')
        for row in data['sessions']:
            current = archive.sweeps(row, SLOTS, archived=True)
            require(len(current[archive.SHORT]) == len(current[SLOTS]) == 1,
                    f'barrido Y1 historico incompleto o contradictorio en {name}')
            require(not archive.reserve(seen, current), f'prefijo Y1 historico repetido en {name}')
    require({length: len(keys) for length, keys in seen.items()} == {96: 68, 104: 18},
            'reserva historica GAIN incompleta')
    return seen


def load(path):
    """La cantidad puede ser menor tras una interrupcion, nunca mayor que la prevista."""
    order = host.OUTPUTS.get(path.name)
    require(order is not None, 'archivo GAIN desconocido')
    data = read_json(path)
    require(isinstance(data, dict) and set(data) == {'order', 'sha256', 'sessions'}
            and data['order'] == order and isinstance(data['sessions'], list)
            and len(data['sessions']) <= len(order), 'esquema u orden GAIN incorrecto')
    host.check_image(path, data['sha256'])
    return data


def inspect(path, seen):
    """Reserva todo barrido util incluso si su intento no supera la auditoria."""
    data = load(path)
    invalid = {}
    for i in range(len(data['order'])):
        if i >= len(data['sessions']):
            invalid[i] = 'sin iniciar'
            continue
        row = data['sessions'][i]
        repeated = archive.reserve(seen, archive.sweeps(row))
        try:
            require(not repeated, 'barrido Y1 ya utilizado')
            host.validate(row, i, path.name)
            if not scheduled(row):
                invalid[i] = CALENDAR
            elif path.name != CONTROL and any(p['dt'] > LIMIT for p in row['ph'][1:]):
                invalid[i] = TIMING
        except ValueError as exc:
            invalid[i] = str(exc)
    return data, invalid


def check_control(path, seen=None):
    """Exige el calendario completo sin condicionar la admision a aciertos ni a 40 ms."""
    path = Path(path).with_name(CONTROL)
    data, invalid = inspect(path, history(path) if seen is None else seen)
    require(not invalid, 'control tecnico GAIN incompleto o fallido')
    return data


def prerequisites(path):
    """Para B se reserva A sin exigir un resultado favorable ni repetir sus intentos."""
    path = Path(path)
    require(path.name in host.OUTPUTS, 'archivo GAIN desconocido')
    seen = history(path)
    if path.name in SERIES:
        check_control(path, seen)
        if path.name == SERIES[1]:
            for row in load(path.with_name(SERIES[0]))['sessions']:
                archive.reserve(seen, archive.sweeps(row))
    return seen


def read_series(path):
    """Devuelve el documento y los vetos por indice desde cero sin compactar filas."""
    return inspect(Path(path), prerequisites(path))


class Trial(NamedTuple):
    """Los dos brazos conservan su denominador y comparten el mismo reinicio."""
    block: str
    index: int
    mode: int
    u: Counter
    w: Counter

    def delta(self, key):
        """La diferencia siempre se expresa como aciertos de W menos aciertos de U."""
        return self.w[key] - self.u[key]


def trial(name, row):
    """Cuenta una vez cada pareja y conserva las ausencias en ambos desenlaces."""
    arms = Counter(), Counter()
    for j in range(PAIRS):
        i = CALIBRATION + 2*j
        a, b = row['join'][i:i+2]
        first, second = a['accepted'], b['accepted']
        arm = arms[weighted(j, row['inv'])]
        arm.update(previstas=1, primera=first, pareja=int(first or second), ambas=first*second,
                   sola=int(not first and second and not b['used']), rescate=second*b['used'],
                   fallida=int(not (first or second)), sumas=b['used'],
                   falta_primera=1-a['trust'], falta_segunda=1-b['trust'])
    for c in arms:
        require(c['previstas'] == PER_ARM == c['pareja'] + c['fallida']
                and c['pareja'] == c['primera'] + c['sola'] + c['rescate'],
                'recuento de parejas GAIN incoherente')
    return Trial(name, row['index'], row['mode'], *arms)


def trials(blocks, names):
    """Los intervalos tardios quedan como descriptivos y mantienen su veto separado."""
    return [trial(name, row) for name, (data, invalid) in zip(names, blocks, strict=True)
            for i, row in enumerate(data['sessions']) if invalid.get(i) in (None, TIMING, CALENDAR)]


def summarize(rows, key):
    """Cuenta el apoyo entre reinicios y exige ventaja en ambos bloques y modos agregados."""
    u, w = sum(x.u[key] for x in rows), sum(x.w[key] for x in rows)
    positive = sum(x.delta(key) > 0 for x in rows)
    blocks = tuple(sum(x.delta(key) for x in rows if x.block == name) for name in SERIES)
    modes = tuple(sum(x.delta(key) for x in rows if x.mode == m) for m in (2, 3))
    passed = (len(rows) == RESETS and w-u >= MIN_GAIN and positive >= MIN_POSITIVE
              and min(*blocks, *modes) > 0)
    return u, w, positive, blocks, modes, passed


def selected(blocks):
    """Ningun desenlace o reinicio compensa un veto en el otro."""
    if len(blocks) != len(SERIES) or any(invalid for _, invalid in blocks):
        return False
    rows = trials(blocks, SERIES)
    return all(summarize(rows, key)[-1] for key in ENDPOINTS)


def evaluate(path):
    """Relee una sola vez el historial, control, A y B y emite la decision conjunta."""
    path = Path(path)
    require(path.name == SERIES[1], 'la seleccion conjunta requiere gain_b.json')
    seen = prerequisites(path.with_name(SERIES[0]))
    blocks = tuple(inspect(path.with_name(name), seen) for name in SERIES)
    return blocks, selected(blocks)


def describe_group(label, rows, planned):
    """Los recuentos no verificados se distinguen de las oportunidades sin asignacion."""
    n = len(rows)*PER_ARM
    print(label, 'por brazo verificadas', f'{n}/{planned*PER_ARM}', 'sin verificar', planned*PER_ARM-n)
    for key in ENDPOINTS:
        u, w = sum(x.u[key] for x in rows), sum(x.w[key] for x in rows)
        print(label, key, 'U', f'{u}/{n}', 'W', f'{w}/{n}', 'diferencia', w-u)


def describe_session(name, index, row, reason, coverage, groups):
    """Muestra todos los vetos y cada intervalo fuera de calendario o de cadencia."""
    label = f"{name} sesion {index+1} modo {host.OUTPUTS[name][index]} inv {INVERSIONS[name][index]}"
    if reason is not None:
        print(label, 'FAIL', reason)
        if reason not in (TIMING, CALENDAR):
            status = row.get('status') if isinstance(row, dict) else None
            print(label, 'estado', status, 'sin verificar', PAIRS, 'parejas y', SLOTS-1, 'intervalos')
            return
    counts = host.validate(row, index, name)
    coverage.update(counts)
    cal = row['join'][:CALIBRATION]
    print(label, 'integridad PASS', dict(counts), 'calibracion fiables y aciertos',
          sum(j['trust'] for j in cal), sum(j['accepted'] for j in cal),
          'alt maximo', max(p['alt'] for p in row['probe']))
    print(label, 'CRC y UPER', row['si']['si_crc'], row['full']['status0'],
          'sobre asignaciones', row['si']['grants'])
    t = trial(name, row)
    print(label, 'U', dict(t.u), 'W', dict(t.w))
    print(label, 'diferencias primera y pareja', *(t.delta(k) for k in ENDPOINTS))
    for group, times, zone in zip(groups, hold.intervals(row['ph']),
                                  ('calibracion', 'entrada', 'interior'), strict=True):
        group.extend(times)
        print(label, zone, 'a 40 ms', f'{sum(v.valid for v in times)}/{len(times)}',
              'ciclos min max', min(v.dt for v in times), max(v.dt for v in times))
    for i, p in enumerate(row['ph'][1:], 1):
        if p['step'] != 2 or not 0 < p['dt'] <= LIMIT:
            print(label, 'intervalo hasta PH', i, 'pasos', p['step'], 'ciclos', p['dt'])


def report(path):
    """El control y A tienen salida tecnica. Solo B puede seleccionar una variante."""
    path = Path(path)
    if path.name == SERIES[1]:
        names = SERIES
        blocks, passed = evaluate(path)
    else:
        names, blocks = (path.name,), (read_series(path),)
        passed = not blocks[0][1]
    technical = path.name == CONTROL
    total = sum(len(host.OUTPUTS[name]) for name in names)
    coverage, groups = Counter(), ([], [], [])
    rows = trials(blocks, names)
    print('Historicos Y1 verificados 16 archivos 68 prefijos de 96 y 18 barridos de 104')
    print('Control tecnico fuera del contraste' if technical else 'Control tecnico previo PASS')
    for name, (data, invalid) in zip(names, blocks, strict=True):
        print('GAIN', name, 'orden', data['order'], 'inversion', INVERSIONS[name], 'SHA256', data['sha256'])
        for i in range(len(data['order'])):
            row = data['sessions'][i] if i < len(data['sessions']) else None
            describe_session(name, i, row, invalid.get(i), coverage, groups)
        group = [x for x in rows if x.block == name]
        describe_group(name, group, len(data['order']))
        for mode in (2, 3):
            describe_group(f'{name} modo {mode}', [x for x in group if x.mode == mode],
                           data['order'].count(str(mode)))

    n = total * SLOTS
    expected = dict(Y1=2*n, G1=2*PAIRS*total, SF5=n, SF6=n, PROBE=4*total, pares=PAIRS*total)
    intact = len(rows) == total and all(coverage[k] == v for k, v in expected.items())
    print('Cobertura validada', *(f'{k} {coverage[k]}/{v}' for k, v in expected.items()))
    print('Integridad GAIN', result(intact), f'{len(rows)}/{total}', 'vetos incluidos tiempos',
          sum(len(invalid) for _, invalid in blocks))
    print('Observaciones completas', coverage['completas'], 'ausentes', coverage['ausentes'],
          'sin verificar', (total-len(rows))*2*PAIRS)
    for label, group, size in zip(('Calibracion', 'Entrada', 'Interior'), groups,
                                  (CALIBRATION-1, 1, hold.INTERNAL), strict=True):
        hold.describe_times(label, group, total*size)
    expected_times = total * (SLOTS-1)
    steps = sum(t.step == 2 and t.dt > 0 for group in groups for t in group)
    on_time = sum(t.valid for group in groups for t in group)
    print('Calendario', result(steps == expected_times), f'{steps}/{expected_times}')
    print('Cadencia 40 ms', result(on_time == expected_times), f'{on_time}/{expected_times}', 'limite', LIMIT)
    passed = passed and intact and steps == expected_times and (technical or on_time == expected_times)
    if technical:
        print('Control tecnico GAIN', result(passed))
    elif path.name == SERIES[0]:
        print('Bloque A', result(passed), 'seleccion pendiente de B incluso con vetos en A')
    else:
        for mode in (2, 3):
            describe_group(f'modo agregado {mode}', [x for x in rows if x.mode == mode], RESETS//2)
        describe_group('Total', rows, RESETS)
        print('Techo de seleccion por desenlace con U desde', TOTAL-MIN_GAIN+1, 'de', TOTAL)
        for key in ENDPOINTS:
            u, w, positive, deltas, modes, ok = summarize(rows, key)
            print(key, 'diferencia', w-u, 'minimo', MIN_GAIN, 'reinicios positivos',
                  f'{positive}/{RESETS}', 'minimo', MIN_POSITIVE, 'bloques', deltas, 'modos', modes,
                  'techo impide seleccionar', u > TOTAL-MIN_GAIN, 'criterio numerico', result(ok))
        print('Seleccion conjunta W', result(passed))
    return passed


def self_test():
    """Ejecuta las pruebas sinteticas sin abrir imagen, registros ni dispositivos."""
    import unittest
    import gain_reader_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(gain_reader_test)
    require(suite.countTestCases() > 0, 'sin pruebas de GAIN')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('gain_metrics.py gaincheck.json | gain_a.json | gain_b.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Auditoria GAIN FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
