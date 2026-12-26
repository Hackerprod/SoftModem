# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita MIDPOINT y separa los margenes observados de las decisiones admitidas."""
from collections import Counter
from pathlib import Path
from statistics import median
import sys

from confirmhold_metrics import result
from margin_host import require
import midpoint_host as host
from midpoint_host import CALIBRATION, CONTROL, INVERSIONS, ORDER, PAIRS, SERIES, SLOTS, geometry, history
from truth_metrics import ERRORS, LIMIT
import twin_metrics as reader
from twin_metrics import (CLASSES, COMPARISONS, EXCLUSIONS, IDENTITIES, MIN_COUNT, MIN_MAGNITUDE,
                          MODES, ORDERS, PHASES, RESETS, TOTAL, ZONES, describe, describe_times,
                          tally)
import twin_wire as wire


# Las llamadas directas desde otros informes tambien aplican el contexto completo.
load = host.scope()(reader.load)
inspect = host.scope()(reader.inspect)
check_control = host.check_control
prerequisites = host.scope()(reader.prerequisites)
read_series = host.scope()(reader.read_series)
positions = host.scope()(reader.positions)
grouped = host.scope()(reader.grouped)
direction = host.scope()(reader.direction)


@host.scope()
def evaluate(path):
    """Mantiene los archivos A y B separados, con el control fuera de ambas series."""
    require(Path(path).name == SERIES[1], 'la evaluacion conjunta requiere midpoint_b.json')
    return reader.evaluate(path)


def spread(values):
    """Conserva las tres estadisticas en sus unidades originales incluso con signo."""
    values = list(values)
    return (min(values), median(values), max(values)) if values else ('N/D',)*3


def describe_geometry(label, windows, expected):
    """Las detecciones y los ajustes incluyen calibracion, identidades y ausencias."""
    n = len(windows)
    locked = sum(w.lock for w in windows)
    grants = sum(w.grant for w in windows)
    print(label, 'geometria PH', f'{n}/{expected}', 'sin verificar', expected-n,
          'detecciones', f'{locked}/{n}', 'asignaciones', grants, 'ausencias', n-grants,
          'errores geometricos', sum(bool(w.issues) for w in windows),
          'vetos PH', sum(w.veto for w in windows))
    print(label, 'min mediana max', 'latencia de marca en ciclos', *spread(w.latency for w in windows),
          'offset en ciclos', *spread(w.offset for w in windows),
          'nominal', *spread(w.nominal for w in windows),
          'ajuste CP', *spread(w.cp for w in windows),
          'ajuste con deteccion', *spread(w.cp for w in windows if w.lock))
    print(label, 'min mediana max', 'inicio', *spread(w.start for w in windows),
          'margen izquierdo', *spread(w.left for w in windows),
          'margen derecho', *spread(w.right for w in windows))


def diagnostic(label, row, reason):
    """Separa los vetos de geometria, transporte y calendario sin readmitir el reinicio."""
    try:
        windows = geometry(row)
    except ValueError as exc:
        require(reason is not None, 'sesion admitida con geometria incompleta')
        print(label, 'geometria N/D', exc)
        windows = ()
    if reason is not None:
        label += ' fuera de admision'
        for w in windows:
            if w.issues:
                print(label, f'PH{w.i}', *w.issues, 'offset', w.offset, 'nominal', w.nominal,
                      'lock', w.lock, 'cp', w.cp, 'inicio', w.start, 'margenes', w.left, w.right)
        if windows:
            try:
                host.grid_period(row['ph'])
            except ValueError as exc:
                print(label, 'veto independiente de calendario', exc)
            try:
                wire.packets(row, diagnostic=True)
            except ERRORS:
                print(label, 'transporte T1 o enlaces no verificables')
            else:
                print(label, 'errores declarados T1END', row['twin']['err'])
    describe_geometry(label, windows, SLOTS)
    return windows


def verdict(rows):
    """El saldo y su magnitud solo se publican con los ocho reinicios admitidos."""
    sign, magnitude, balances = reader.direction(rows)
    for key, values in balances.items():
        print('Saldos', key, values)
    print('Apoyo positivo negativo empates',
          *(sum((x > 0)-(x < 0) == s for x in balances['reinicios']) for s in (1, -1, 0)),
          'minimo', MIN_COUNT)
    print('Direccion', {1: 'repetida a favor de W', -1: 'repetida a favor de U', 0: 'inconsistente'}[sign])
    print('Magnitud absoluta', abs(tally(rows)['saldo']), 'de', TOTAL,
          'alcanza', f'{MIN_MAGNITUDE}/{TOTAL}', result(magnitude), 'lecturas dependientes')


@host.scope()
def report(path):
    """Conserva el denominador planificado incluso si falta el primer o ultimo reinicio."""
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
    admitted, excluded = [], []
    print('Historicos Y1 verificados 18 archivos', host.HISTORY[96], 'prefijos de 96 y',
          host.HISTORY[SLOTS], 'barridos de 104')
    print('Adelanto solicitado', host.advance(), 'ciclos. Latencia hasta la marca de captura.')
    print('Control tecnico fuera del contraste' if technical else 'Control tecnico previo PASS')
    for name, (data, invalid) in zip(names, blocks, strict=True):
        print('MIDPOINT', name, 'orden', data['order'], 'inversion', INVERSIONS[name],
              'SHA256', data['sha256'])
        current = []
        for i in range(len(data['order'])):
            row = data['sessions'][i] if i < len(data['sessions']) else None
            reason = invalid.get(i)
            label = f'{name} sesion {i+1}'
            windows = diagnostic(label, row, reason)
            (admitted if reason is None else excluded).extend(windows)
            current.extend(reader.session(name, i, row, reason, coverage, times))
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
    intact = intact and valid == total and len(admitted) == n and all(coverage[k] == v for k, v in expected.items())
    describe_geometry('Total observado', admitted+excluded, n)
    describe_geometry('Total admitido', admitted, valid*SLOTS)
    if valid < total:
        describe_geometry('Total fuera de admision', excluded, (total-valid)*SLOTS)
    print('Cobertura validada', *(f'{k} {coverage[k]}/{v}' for k, v in expected.items()))
    print('Integridad MIDPOINT', result(intact), f'{valid}/{total}', 'vetos o ausencias', total-valid)
    for zone, group, size, step in zip(ZONES, times, (CALIBRATION-1, 1, SLOTS-CALIBRATION-1),
                                       (2, 6, 6), strict=True):
        describe_times(zone, group, total*size, step)
    print('Calendario verificado', f'{sum(map(len,times))}/{total*(SLOTS-1)}',
          'PH8 a PH103 nominal 11.4 s por reinicio, 96/286 oportunidades de 40 ms, 190 sin observar')
    print('Sin dictamen de continuidad a 40 ms ni seleccion de variante. Limite de 40 ms', LIMIT)
    if technical:
        print('Control tecnico MIDPOINT', result(intact))
    elif not joint:
        print('Bloque A', result(intact), 'B sigue previsto incluso con vetos en A')
    elif not intact:
        print('Direccion y magnitud sin evaluar por cobertura o integridad')
    else:
        verdict(rows)
    return intact


def self_test():
    """La bateria usa exclusivamente los registros sinteticos en memoria."""
    import unittest
    import midpoint_reader_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(midpoint_reader_test)
    require(suite.countTestCases() > 0, 'sin pruebas de MIDPOINT')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('midpoint_metrics.py midpointcheck.json | midpoint_a.json | midpoint_b.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Auditoria MIDPOINT FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
