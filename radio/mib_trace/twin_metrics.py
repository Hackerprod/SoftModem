# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reproduce la admision TWIN y separa el signo repetido de la magnitud descriptiva."""
from collections import Counter
from itertools import product
from pathlib import Path
from statistics import median
import sys
from typing import NamedTuple

import angle_metrics as archive
from boundary_metrics import load as read_json
from confirmhold_metrics import intervals, result
import gain_host
import gain_metrics
from margin_host import require
from truth_metrics import ERRORS, LIMIT
import twin_host as host
from twin_host import CALIBRATION, CONTROL, INVERSIONS, ORDER, PAIRS, SERIES, SLOTS
import twin_wire as wire

RESETS = len(SERIES) * len(ORDER)
IDENTITIES = sum(2*wire.identity(j) for j in range(PAIRS))
COMPARISONS = 2*PAIRS - IDENTITIES
TOTAL = RESETS * COMPARISONS
MIN_COUNT = 5
MIN_MAGNITUDE = (TOTAL * 20 + 191) // 192
CLASSES = ('11', '10', '01', '00')
EXCLUSIONS = ('ausente', 'tecnico', 'veto', 'excluida', 'sin_verificar')
PHASES = (0, 2, 4, 6)
MODES = (2, 3)
ORDERS = ('UW', 'WU')
ZONES = ('calibracion', 'entrada', 'interior')


def history(path):
    """Anade ambos prefijos de GAIN al historial de ANGLE incluso si hubo un veto."""
    seen = gain_metrics.history(path)
    data = read_json(Path(path).with_name(gain_host.CONTROL))
    require(isinstance(data, dict) and data.get('order') == '23'
            and isinstance(data.get('sessions'), list) and len(data['sessions']) == 2,
            'historico gaincheck incompleto')
    for row in data['sessions']:
        current = archive.sweeps(row, SLOTS, archived=True)
        require(len(current[archive.SHORT]) == len(current[SLOTS]) == 1,
                'barrido Y1 historico de gaincheck incompleto o contradictorio')
        require(not archive.reserve(seen, current), 'prefijo Y1 historico repetido en gaincheck')
    require({k: len(v) for k, v in seen.items()} == {96: 70, 104: 20},
            'reserva historica TWIN incompleta')
    return seen


def load(path):
    """Comprueba la imagen y la capacidad sin exigir que se iniciaran todos los intentos."""
    order = host.OUTPUTS.get(path.name)
    require(order is not None, 'archivo TWIN desconocido')
    data = read_json(path)
    require(isinstance(data, dict) and set(data) == {'order', 'sha256', 'sessions'}
            and data['order'] == order and isinstance(data['sessions'], list)
            and len(data['sessions']) <= len(order), 'esquema u orden TWIN incorrecto')
    host.check_image(path, data['sha256'])
    return data


def inspect(path, seen):
    """Reserva incluso las rondas de los intentos fallidos. Los indices nunca se compactan."""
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
        except ValueError as exc:
            invalid[i] = str(exc)
    return data, invalid


def check_control(path, seen=None):
    """Solo el programa integro y la cobertura por celda abren el ensayo principal."""
    path = Path(path).with_name(CONTROL)
    data, invalid = inspect(path, history(path) if seen is None else seen)
    require(not invalid, 'control tecnico TWIN incompleto o fallido')
    return data


def prerequisites(path):
    """Reserva A antes de B cualquiera que sea el resultado de sus cuatro intentos."""
    path = Path(path)
    require(path.name in host.OUTPUTS, 'archivo TWIN desconocido')
    seen = history(path)
    if path.name in SERIES:
        check_control(path, seen)
        if path.name == SERIES[1]:
            for row in load(path.with_name(SERIES[0]))['sessions']:
                archive.reserve(seen, archive.sweeps(row))
    return seen


def read_series(path):
    """Devuelve el archivo y las exclusiones por indice desde cero."""
    return inspect(Path(path), prerequisites(path))


def evaluate(path):
    """Lee control y ambos bloques una sola vez. Devuelve datos y admision tecnica conjunta."""
    path = Path(path)
    require(path.name == SERIES[1], 'la evaluacion conjunta requiere twin_b.json')
    seen = prerequisites(path.with_name(SERIES[0]))
    blocks = tuple(inspect(path.with_name(name), seen) for name in SERIES)
    return blocks, all(not invalid for _, invalid in blocks)


class Position(NamedTuple):
    """Cada posicion planificada existe tambien si la sesion fue vetada o no se inicio."""
    block: str
    index: int
    mode: int
    phase: int
    order: str
    identity: bool
    status: str
    value: wire.Observation | None


def positions(name, i, row, reason):
    """Interpreta solo asignaciones fiables admitidas y separa las dos clases de control."""
    mode, inv = int(host.OUTPUTS[name][i]), int(INVERSIONS[name][i])
    reasons = {}
    if reason is None:
        values = wire.unpack(row)
    else:
        values = [None] * (SLOTS-CALIBRATION)
        try:
            reasons = wire.diagnostic(row)
        except ERRORS:
            # Ni un error de transporte ni un reinicio ausente se convierten en dos fallos.
            pass
    result_rows = []
    for t, x in enumerate(values):
        j, h = divmod(t, 2)
        phase, order = 2*(mode-2)+4*h, ORDERS[wire.weighted(j, inv, h)]
        if reason is not None:
            status = reasons.get(CALIBRATION+t, 'sin_verificar')
        elif x is None:
            status = 'ausente'
        else:
            status = 'identica' if x.identity else x.outcome
        result_rows.append(Position(name, i+1, mode, phase, order, wire.identity(j), status, x))
    return result_rows


def tally(rows):
    """Todas las previstas mantienen su clase de plan. Ninguna identidad vota en U W."""
    totals = Counter()
    for r in rows:
        prefix = 'id_' if r.identity else ''
        totals[prefix+'previstas'] += 1
        totals[prefix+r.status] += 1
        if r.value is not None:
            x = r.value
            totals[prefix+('temporal' if x.arena else 'propia')] += 1
            totals[prefix+'igual_entrada'] += x.same_input
            if not r.identity:
                totals.update(z_plus=x.z_plus, z_minus=x.z_minus)
    totals['comparables'] = sum(totals[k] for k in CLASSES)
    totals['U'] = totals['11'] + totals['10']
    totals['W'] = totals['11'] + totals['01']
    totals['saldo'] = totals['01'] - totals['10']
    require(totals['comparables'] + sum(totals[k] for k in EXCLUSIONS) == totals['previstas']
            and totals['id_identica'] + sum(totals['id_'+k] for k in EXCLUSIONS) == totals['id_previstas'],
            'denominadores TWIN incoherentes')
    return totals


def grouped(rows):
    """Reconstruye todos los grupos exigidos sin compensar un cruce vacio con otro."""
    keys = {
        'reinicios': tuple(product(SERIES, range(1, len(ORDER)+1))),
        'bloques': SERIES,
        'modos': MODES,
        'bloque_modo': tuple(product(SERIES, MODES)),
        'ordenes': ORDERS,
        'fases': PHASES,
    }
    groups = {name: {key: [] for key in values} for name, values in keys.items()}
    for r in rows:
        cells = ((r.block, r.index), r.block, r.mode, (r.block, r.mode), r.order, r.phase)
        for group, key in zip(groups.values(), cells, strict=True):
            group[key].append(r)
    return groups


def direction(rows):
    """El minimo de cinco y el signo de cada agregado son independientes de la magnitud."""
    counts = tally(rows)
    require(counts['previstas'] == TOTAL and counts['id_previstas'] == RESETS*IDENTITIES
            and not any(counts[p+k] for p in ('', 'id_') for k in EXCLUSIONS[1:]),
            'contraste TWIN sin cobertura completa')
    balances = {name: tuple(tally(v)['saldo'] for v in groups.values())
                for name, groups in grouped(rows).items()}
    resets = balances['reinicios']
    sign = 0
    for candidate in (-1, 1):
        if (sum(x*candidate > 0 for x in resets) >= MIN_COUNT
                and all(x*candidate > 0 for key, a in balances.items() if key != 'reinicios' for x in a)):
            sign = candidate
    return sign, abs(counts['saldo']) >= MIN_MAGNITUDE, balances


def ratio(n, d):
    """Conserva numerador y denominador sin imputar una tasa si no hay observaciones."""
    return f'{n}/{d} ({100*n/d:.2f}%)' if d else 'N/D (0/0)'


def describe(label, rows):
    """Publica las cuatro clases, los dos denominadores y las oportunidades excluidas."""
    n = tally(rows)
    p, c = n['previstas'], n['comparables']
    print(label, 'comparables', f'{c}/{p}', *(f'{k} {n[k]}' for k in EXCLUSIONS),
          'identidades', f"{n['id_identica']}/{n['id_previstas']}",
          *(f"id_{k} {n['id_'+k]}" for k in EXCLUSIONS))
    print(label, *(f'{k} {n[k]}' for k in CLASSES), 'saldo', n['saldo'],
          'recuperacion', ratio(n['01'], n['00']+n['01']), 'perdida', ratio(n['10'], n['11']+n['10']),
          'Z+', n['z_plus'], 'Z-', n['z_minus'])
    # Una sesion vetada no equivale a ochenta fallos sobre lo programado.
    unknown = any(n[k] for k in EXCLUSIONS[1:])

    def planned(k):
        """Solo una ausencia confirmada permite completar la tasa sobre lo previsto."""
        return f'{n[k]}/{p} sin estimar' if unknown else ratio(n[k], p)

    print(label, 'clases sobre previstas', *(f'{k} {planned(k)}' for k in CLASSES))
    print(label, 'clases sobre comparables', *(f'{k} {ratio(n[k], c)}' for k in CLASSES))
    for arm in ('U', 'W'):
        print(label, arm, 'aciertos verificados sobre previstas', planned(arm),
              'sobre comparables', ratio(n[arm], c))
    print(label, 'temporal propia en comparaciones', n['temporal'], n['propia'],
          'en identidades', n['id_temporal'], n['id_propia'], 'entradas iguales en comparaciones',
          n['igual_entrada'])


def describe_times(label, group, expected, step):
    """La referencia de 40 ms conserva su significado aunque aqui se programen seis pasos."""
    valid = sum(t.step == step and t.dt > 0 for t in group)
    dt = [t.dt for t in group]
    grid = [t.grid for t in group]
    print(label, 'paso previsto', step, 'positivos', f'{valid}/{expected}',
          'pasos observados', dict(Counter(t.step for t in group)),
          'a 40 ms', f'{sum(t.valid for t in group)}/{expected}')
    if dt:
        print(label, 'ciclos min mediana max', min(dt), median(dt), max(dt),
              'rejilla', min(grid), median(grid), max(grid), 'ciclos totales', sum(dt))


def session(name, i, row, reason, coverage, times):
    """Reporta el motivo del veto sin perder el turno ni acreditar una sesion parcial."""
    label = f'{name} sesion {i+1} modo {host.OUTPUTS[name][i]} inv {INVERSIONS[name][i]}'
    readings = positions(name, i, row, reason)
    if reason is not None:
        print(label, 'FAIL', reason, 'estado', row.get('status') if isinstance(row, dict) else None)
        try:
            problems = wire.diagnostic(row)
        except ERRORS:
            print(label, 'sin diagnostico completo T1 e Y1')
        else:
            print(label, 'T1END err', row['twin']['err'], 'PH con incidencias o ausencias',
                  {k: v for k, v in problems.items() if v != 'excluida'})
            for zone, group, step in zip(ZONES, intervals(row['ph']), (2, 6, 6), strict=True):
                describe_times(f'{label} fuera de admision {zone}', group, len(group), step)
            try:
                host.grid_period(row['ph'])
            except ValueError as exc:
                print(label, 'calendario fuera de admision FAIL', str(exc))
    else:
        counts = host.validate(row, i, name)
        coverage.update(counts)
        cal = row['join'][:CALIBRATION]
        print(label, 'integridad PASS', dict(counts), 'calibracion fiables aciertos sumas',
              *(sum(j[k] for j in cal) for k in ('trust', 'accepted', 'used')),
              'alt maximo', max(p['alt'] for p in row['probe']))
        print(label, 'CRC y UPER primarios', row['si']['si_crc'], row['full']['status0'],
              'sobre asignaciones', row['si']['grants'], 'HYP misma epoca y cambio', row['hyp']['h8'],
              row['hyp']['h6'], 'sin distinguir una o dos vueltas')
        print(label, 'pasos', sum(p['step'] for p in row['ph']), 'saltos', row['grid']['skips'],
              'ciclos DUAL', row['dual']['total'], 'sobre 40 ms', row['dual']['above'],
              'periodo abierto en ciclos', *map(str, host.grid_period(row['ph'])))
        for zone, group, series, step in zip(ZONES, intervals(row['ph']), times, (2, 6, 6), strict=True):
            describe_times(f'{label} {zone}', group, len(group), step)
            series.extend(group)
    describe(label, readings)
    return readings


def report(path):
    """Solo la integridad decide el codigo de salida. El contraste requiere ambos bloques."""
    path = Path(path)
    joint = path.name == SERIES[1]
    if joint:
        names = SERIES
        blocks, intact = evaluate(path)
    else:
        names, blocks = (path.name,), (read_series(path),)
        intact = not blocks[0][1]
    technical = path.name == CONTROL
    total = sum(len(host.OUTPUTS[name]) for name in names)
    coverage, times, rows = Counter(), ([], [], []), []
    print('Historicos Y1 verificados 17 archivos 70 prefijos de 96 y 20 barridos de 104')
    print('Control tecnico fuera del contraste' if technical else 'Control tecnico previo PASS')
    for name, (data, invalid) in zip(names, blocks, strict=True):
        print('TWIN', name, 'orden', data['order'], 'inversion', INVERSIONS[name], 'SHA256', data['sha256'])
        current = []
        for i in range(len(data['order'])):
            row = data['sessions'][i] if i < len(data['sessions']) else None
            current.extend(session(name, i, row, invalid.get(i), coverage, times))
        rows.extend(current)
        describe(name, current)
        for mode in MODES:
            describe(f'{name} modo {mode}', [r for r in current if r.mode == mode])
    for label, keys, field in (('modo', MODES, 'mode'), ('fase', PHASES, 'phase'), ('orden', ORDERS, 'order')):
        for key in keys:
            describe(f'{label} {key}', [r for r in rows if getattr(r, field) == key])
    describe('Total', rows)
    n = total * SLOTS
    expected = dict(Y1=2*n, T1=wire.COPIES*total, SF5=n, SF6=n, PROBE=4*total, pares=PAIRS*total)
    valid = total - sum(len(invalid) for _, invalid in blocks)
    intact = intact and valid == total and all(coverage[k] == v for k, v in expected.items())
    print('Cobertura validada', *(f'{k} {coverage[k]}/{v}' for k, v in expected.items()))
    print('Integridad TWIN', result(intact), f'{valid}/{total}', 'vetos o ausencias', total-valid)
    for zone, group, size, step in zip(ZONES, times, (CALIBRATION-1, 1, SLOTS-CALIBRATION-1),
                                        (2, 6, 6), strict=True):
        describe_times(zone, group, total*size, step)
    print('Calendario verificado', f'{sum(map(len,times))}/{total*(SLOTS-1)}',
          'PH8 a PH103 nominal 11.4 s por reinicio, 96/286 oportunidades de 40 ms, 190 sin observar')
    print('Sin dictamen de continuidad a 40 ms ni seleccion de variante. Limite de 40 ms', LIMIT)
    if technical:
        print('Control tecnico TWIN', result(intact))
    elif not joint:
        print('Bloque A', result(intact), 'B sigue previsto incluso con vetos en A')
    elif not intact:
        print('Direccion y magnitud sin evaluar por cobertura o integridad')
    else:
        sign, magnitude, balances = direction(rows)
        for key, values in balances.items():
            print('Saldos', key, values)
        print('Apoyo positivo negativo empates', *(sum((x > 0)-(x < 0) == s for x in balances['reinicios'])
                                                        for s in (1, -1, 0)), 'minimo', MIN_COUNT)
        print('Direccion', {1: 'repetida a favor de W', -1: 'repetida a favor de U', 0: 'inconsistente'}[sign])
        print('Magnitud absoluta', abs(tally(rows)['saldo']), 'de', TOTAL,
              'alcanza', f'{MIN_MAGNITUDE}/{TOTAL}', result(magnitude), 'lecturas dependientes')
    return intact


def self_test():
    """Los archivos, las lineas y el puerto de las pruebas existen solo en memoria."""
    import unittest
    import twin_reader_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(twin_reader_test)
    require(suite.countTestCases() > 0, 'sin pruebas de TWIN')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('twin_metrics.py twincheck.json | twin_a.json | twin_b.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Auditoria TWIN FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
