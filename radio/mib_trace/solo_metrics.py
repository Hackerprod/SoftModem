# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reproduce SOLO separando integridad, calendario, cadencia y continuidad."""
from collections import Counter
from pathlib import Path
import sys

from boundary_metrics import load as read_json
import confirmhold_metrics as hold
from confirmhold_metrics import result
from margin_host import require
import solo_host as host
from solo_host import CALIBRATION, CONTROL, PAIRS, SERIES, SLOTS
import span_wire
from truth_metrics import ERRORS, LIMIT


def sweeps(row):
    """Reconoce tambien una ronda conservada de un intento fallido sin usar su indice de reinicio."""
    if not isinstance(row, dict) or not isinstance(row.get('transport'), dict):
        return set()
    packets = row['transport'].get('packets')
    if not isinstance(packets, list) or len(packets) < SLOTS:
        return set()
    versions = {version: {} for version in span_wire.VERSIONS}
    for text in packets:
        if type(text) is not str or not text.isascii():
            continue
        values = span_wire.decode(text.encode('ascii'))
        if values and values[0] in versions and values[1] < SLOTS:
            versions[values[0]][values[1]] = values[2:]
    # La version y su CRC cambian entre copias. Las filas y su orden deben ser los mismos.
    a, b = versions.values()
    return {tuple(rows[i] for i in range(SLOTS)) for rows in (a, b, a | b) if len(rows) == SLOTS}


def scheduled(row):
    """El control exige los 103 pasos positivos, incluyendo el arranque y la transicion."""
    ph = row['ph']
    return len(ph) == SLOTS and all(p['step'] == 2 and p['dt'] > 0 for p in ph[1:])


def check_control(path):
    """La serie principal depende solo del control tecnico, nunca del numero de aciertos."""
    data, invalid = read_series(Path(path).with_name(CONTROL))
    require(not invalid and all(scheduled(row) for row in data['sessions']),
            'control tecnico SOLO incompleto o fallido')
    return data


def read_series(path):
    """Devuelve los datos originales y los motivos de exclusion por indice desde cero."""
    path = Path(path)
    order = host.OUTPUTS.get(path.name)
    require(order is not None, 'archivo SOLO desconocido')
    seen = set()
    if path.name in SERIES:
        previous = check_control(path)['sessions'].copy()
        if path.name == SERIES[1]:
            # El resultado de A no decide si se mide B. Los barridos de A quedan reservados.
            first = read_json(path.with_name(SERIES[0]))
            require(isinstance(first, dict) and isinstance(first.get('sessions'), list),
                    'no se pueden contrastar los barridos del primer bloque')
            previous.extend(first['sessions'])
        for row in previous:
            seen.update(sweeps(row))
    data = read_json(path)
    require(isinstance(data, dict) and set(data) == {'order', 'sha256', 'sessions'}
            and data['order'] == order, 'esquema u orden SOLO incorrecto')
    host.check_image(path, data['sha256'])
    rows = data['sessions']
    require(isinstance(rows, list) and len(rows) <= len(order), 'numero de reinicios SOLO incorrecto')
    invalid = {}
    for index in range(len(order)):
        if index >= len(rows):
            invalid[index] = 'sin iniciar'
            continue
        row = rows[index]
        current = sweeps(row)
        try:
            require(not current.intersection(seen), 'barrido Y1 ya utilizado')
            host.validate(row, index)
        except ValueError as exc:
            invalid[index] = str(exc)
        seen.update(current)
    return data, invalid


def describe_solo(row, counts, technical):
    """Relaciona cada medicion con el intervalo real posterior sin descontar su coste."""
    index = row['index']
    controls, pending = Counter(), []
    for j, (state, cycles) in enumerate(host.pairs(row)):
        i = CALIBRATION + 2*j + 1
        used = row['join'][i]['used']
        if j in host.CONTROL_SLOTS:
            reason = 'suma' if used else 'identidad' if state else 'sin_asignacion'
            controls[reason] += 1
        if not state:
            continue
        after = row['ph'][i+1] if i + 1 < SLOTS else None
        pending.append((i, 'suma' if used else 'control', cycles,
                        after['step'] if after else None, after['dt'] if after else None))
    print('sesion', index, 'turnos de control', dict(controls), 'identicos por paridad',
          counts['paridad0'], counts['paridad1'], 'sumas', counts['sumas'])
    print('sesion', index, 'PH tipo ciclos paso y dt posterior sin descontar', pending)
    if not technical:
        combinations(f"sesion {index} modo {row['mode']}", counts)
    return controls


def combinations(label, counts):
    """Las segundas aisladas nunca se suman a las aceptaciones de la ruta primaria."""
    names = ('11', '10', '01', '00')
    n = counts['sumas']
    require(n == sum(counts[k] for k in names), 'recuento SOLO incoherente')
    delta = counts['01'] - counts['10']
    print(label, 'suma sola', {k: counts[k] for k in names}, 'saldo', f'{delta}/{n}' if n else 'N/D')


def report(path):
    """Conserva el denominador de cada bloque y separa el permiso tecnico de los objetivos."""
    path = Path(path)
    data, invalid = read_series(path)
    technical = path.name == CONTROL
    order, rows = data['order'], data['sessions']
    resets = len(order)
    totals, observed, controls = Counter(), Counter(), Counter()
    by_mode = {2: Counter(), 3: Counter()}
    groups = ([], [], [])
    print('SOLO', path.name, 'orden', order, 'SHA256', data['sha256'])
    print('Controles tecnicos fuera del contraste' if technical else 'Control tecnico previo PASS')
    for i, mode in enumerate(order):
        if i in invalid:
            print('sesion', i+1, 'modo', mode, 'FAIL', invalid[i],
                  'sin verificar', PAIRS, 'parejas y', hold.INTERNAL, 'intervalos B')
            continue
        row = rows[i]
        counts = host.validate(row, i)
        hold.describe(row, counts, groups, totals)
        windows = hold.continuity([j['accepted'] for j in row['join'][CALIBRATION:]])
        print('sesion', i+1, 'aciertos por ventana movil en B', windows.moving)
        controls.update(describe_solo(row, counts, technical))
        observed.update(counts)
        by_mode[int(mode)].update(counts)

    valid = resets - len(invalid)
    n = resets * SLOTS
    expected = Counter(Y1=2*n, SO1=16*resets, SF5=n, SF6=n, PROBE=4*resets, pares=PAIRS*resets)
    intact = valid == resets and all(observed[k] == v for k, v in expected.items())
    print('Cobertura validada', *(f'{k} {observed[k]}/{v}' for k, v in expected.items()))
    print('Integridad SOLO', result(intact), f'{valid}/{resets}', 'vetos o ausencias', len(invalid))
    print('Parejas verificadas', dict(totals), 'sin verificar', PAIRS*(resets-valid))
    print('Controles previstos', len(host.CONTROL_SLOTS)*resets, 'verificados', dict(controls),
          'sin verificar', len(host.CONTROL_SLOTS)*(resets-valid))
    print('Identidad', f"{controls['identidad']}/{observed['controles']}", 'por paridad',
          observed['paridad0'], observed['paridad1'], 'sombras', observed['sombras'])
    hold.describe_times('Calibracion', groups[0], resets*(CALIBRATION-1))
    hold.describe_times('Entrada B', groups[1], resets)
    on_time = hold.describe_times('Interior B', groups[2], resets*hold.INTERNAL)
    steps = sum(t.step == 2 and t.dt > 0 for group in groups for t in group)
    planned = resets * (SLOTS-1)
    calendar = steps == planned
    continued = totals['continuidad'] == resets
    print('Calendario completo de pasos positivos de dos', result(calendar), f'{steps}/{planned}')
    print('Objetivo 40 ms en B', result(on_time), 'limite en ciclos', LIMIT)
    print('Bloques', f"{totals['bloques']}/{resets*hold.BLOCKS}",
          'moviles', f"{totals['moviles']}/{resets*hold.MOVING}",
          'rachas dentro del limite', f"{totals['rachas']}/{resets}")
    print('Continuidad por reinicio', result(continued), f"{totals['continuidad']}/{resets}")
    if technical:
        passed = intact and calendar
        print('Control tecnico SOLO', result(passed))
    else:
        for mode, counts in by_mode.items():
            combinations(f'modo {mode}', counts)
        combinations(path.name, observed)
        passed = intact and on_time and continued
        print('Recepcion y cadencia SOLO', result(passed))
    return passed


def self_test():
    """El banco local no requiere imagen, puerto ni sesiones archivadas."""
    import unittest
    import solo_reader_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(solo_reader_test)
    require(suite.countTestCases() > 0, 'sin pruebas de SOLO')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('solo_metrics.py solocheck.json | solo_a.json | solo_b.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Auditoria SOLO FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
