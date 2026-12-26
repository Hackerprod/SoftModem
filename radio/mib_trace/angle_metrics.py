# SPDX-License-Identifier: AGPL-3.0-or-later
"""Separa procedencia, integridad, calendario, cadencia y continuidad de ANGLE."""
from collections import Counter
from pathlib import Path
import sys

import angle_host as host
from angle_host import CALIBRATION, CONTROL, PAIRS, SERIES, SLOTS
from boundary_metrics import load as read_json
import confirm_host
import confirmhold_metrics as hold
from confirmhold_metrics import result
from margin_host import require
from solo_metrics import scheduled
import span_wire
from truth_metrics import ERRORS, LIMIT

SHORT = confirm_host.SLOTS
# Cada entrada fija el tamano y el orden antes de examinar los desenlaces.
ARCHIVE = {
    (SHORT, '23'): ('spancheck.json', 'scratchcheck.json', 'boundarycheck.json',
                    'tonecheck.json', 'confirmcheck.json'),
    (SHORT, '23232323'): ('scratch.json', 'balance.json', 'boundary.json', 'tone.json', 'confirm.json'),
    (SLOTS, '2323'): ('confirmhold.json',),
    (SLOTS, '23'): ('solocheck.json', 'soloarenacheck.json'),
}


def sweeps(row, size=SLOTS, *, archived=False):
    """Reserva cada ronda disponible y tambien la reconstruccion por indice si faltan copias."""
    found = {SHORT: set(), SLOTS: set()}
    transport = row.get('transport') if isinstance(row, dict) else None
    packets = transport.get('packets') if isinstance(transport, dict) else None
    if not isinstance(packets, list):
        require(not archived, 'historico sin paquetes Y1')
        return found
    turns = {version: {} for version in span_wire.VERSIONS}
    for text in packets:
        fields = span_wire.decode(text.encode('ascii')) if type(text) is str and text.isascii() else None
        if not fields or fields[0] not in turns or fields[1] >= size:
            require(not archived, 'paquete Y1 historico invalido')
            continue
        version, i = fields[:2]
        # El CRC se comprueba en decode. Solo la version cambia entre dos copias.
        body = span_wire.BODY.pack(*fields)[1:]
        if archived:
            require(i not in turns[version], 'indice Y1 historico duplicado')
        turns[version][i] = body
    first, second = turns.values()
    for length in found:
        if length <= size:
            for rows in (first, second, first | second, second | first):
                if all(i in rows for i in range(length)):
                    found[length].add(b''.join(rows[i] for i in range(length)))
    return found


def reserve(seen, current):
    """Una sesion vetada sigue reservando sus rondas frente a los intentos posteriores."""
    repeated = any(seen[size] & group for size, group in current.items())
    for size, group in current.items():
        seen[size].update(group)
    return repeated


def history(path):
    """Exige los trece archivos anteriores, incluidos los reinicios rechazados."""
    seen = {SHORT: set(), SLOTS: set()}
    counts = Counter()
    for (size, order), names in ARCHIVE.items():
        for name in names:
            data = read_json(Path(path).with_name(name))
            require(isinstance(data, dict) and data.get('order') == order
                    and isinstance(data.get('sessions'), list) and len(data['sessions']) == len(order),
                    f'historico incompleto en {name}')
            for row in data['sessions']:
                current = sweeps(row, size, archived=True)
                require(len(current[SHORT]) == len(current[size]) == 1,
                        f'barrido Y1 historico incompleto o contradictorio en {name}')
                require(not reserve(seen, current), f'prefijo Y1 historico repetido en {name}')
                counts[size] += 1
    require(counts == {96: 50, 104: 8} and len(seen[SHORT]) == 58 and len(seen[SLOTS]) == 8,
            'reserva historica Y1 incompleta')
    return seen


def load(path):
    """Vincula cada documento a su orden, imagen y capacidad sin exigir que haya terminado."""
    order = host.OUTPUTS.get(path.name)
    require(order is not None, 'archivo ANGLE desconocido')
    data = read_json(path)
    require(isinstance(data, dict) and set(data) == {'order', 'sha256', 'sessions'}
            and data['order'] == order and isinstance(data['sessions'], list)
            and len(data['sessions']) <= len(order), 'esquema u orden ANGLE incorrecto')
    host.check_image(path, data['sha256'])
    return data


def inspect(path, seen):
    """Mantiene cada rechazo en su posicion y nunca compacta los reinicios ausentes."""
    data = load(path)
    invalid = {}
    for i in range(len(data['order'])):
        if i >= len(data['sessions']):
            invalid[i] = 'sin iniciar'
            continue
        row = data['sessions'][i]
        repeated = reserve(seen, sweeps(row))
        try:
            require(not repeated, 'barrido Y1 ya utilizado')
            host.validate(row, i)
        except ValueError as exc:
            invalid[i] = str(exc)
    return data, invalid


def check_control(path, seen=None):
    """Solo la integridad y los 206 pasos positivos de dos abren ambos bloques."""
    path = Path(path).with_name(CONTROL)
    data, invalid = inspect(path, history(path) if seen is None else seen)
    require(not invalid and all(scheduled(row) for row in data['sessions']),
            'control tecnico ANGLE incompleto o fallido')
    return data


def prerequisites(path):
    """Prepara la reserva sin recursividad ni cambios globales en el lector anterior."""
    path = Path(path)
    require(path.name in host.OUTPUTS, 'archivo ANGLE desconocido')
    seen = history(path)
    if path.name in SERIES:
        check_control(path, seen)
        if path.name == SERIES[1]:
            # A debe existir, pero sus fallos no deciden si se mide B.
            for row in load(path.with_name(SERIES[0]))['sessions']:
                reserve(seen, sweeps(row))
    return seen


def read_series(path):
    """Entrega los datos originales y un motivo por indice excluido desde cero."""
    return inspect(Path(path), prerequisites(path))


def report(path):
    """Distingue el permiso tecnico de las metas fisicas y conserva todos los denominadores."""
    path = Path(path)
    data, invalid = read_series(path)
    technical = path.name == CONTROL
    order = data['order']
    resets = len(order)
    coverage, totals = Counter(), Counter()
    groups = ([], [], [])
    print('ANGLE', path.name, 'orden', order, 'SHA256', data['sha256'])
    print('Historicos Y1 verificados 13 archivos 50 de 96 y 8 de 104 con 58 prefijos distintos')
    print('Control tecnico fuera del contraste' if technical else 'Control tecnico previo PASS')
    for i, mode in enumerate(order):
        if i in invalid:
            print('sesion', i+1, 'modo', mode, 'FAIL', invalid[i],
                  'sin verificar', PAIRS, 'parejas y', hold.INTERNAL, 'intervalos B')
            continue
        row = data['sessions'][i]
        counts = host.validate(row, i)
        coverage.update(counts)
        print('sesion', i+1, 'modo', mode, 'calendario', result(scheduled(row)))
        hold.describe(row, counts, groups, totals)
        windows = hold.continuity([j['accepted'] for j in row['join'][CALIBRATION:]])
        print('sesion', i+1, 'aciertos por ventana movil en B', windows.moving)

    valid = resets - len(invalid)
    n = resets * SLOTS
    expected = dict(Y1=2*n, AG1=2*PAIRS*resets, SF5=n, SF6=n, PROBE=4*resets, pares=PAIRS*resets)
    intact = valid == resets and all(coverage[k] == v for k, v in expected.items())
    print('Cobertura validada', *(f'{k} {coverage[k]}/{v}' for k, v in expected.items()))
    print('Integridad ANGLE', result(intact), f'{valid}/{resets}', 'vetos o ausencias', len(invalid))
    print('Observaciones B', 'completas', coverage['completas'], 'sin asignacion', coverage['ausentes'],
          'sin verificar', hold.ACTIVE*(resets-valid), 'previstas', hold.ACTIVE*resets)
    print('Parejas verificadas', dict(totals), 'sin verificar', PAIRS*(resets-valid))
    hold.describe_times('Calibracion', groups[0], resets*(CALIBRATION-1))
    hold.describe_times('Entrada B', groups[1], resets)
    on_time = hold.describe_times('Interior B', groups[2], resets*hold.INTERNAL)
    steps = sum(v.step == 2 and v.dt > 0 for group in groups for v in group)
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
        print('Control tecnico ANGLE', result(passed))
    else:
        passed = intact and on_time and continued
        print('Recepcion y cadencia ANGLE', result(passed))
    return passed


def self_test():
    """El banco usa solo tramas y documentos sinteticos en memoria."""
    import unittest
    import angle_reader_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(angle_reader_test)
    require(suite.countTestCases() > 0, 'sin pruebas de ANGLE')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('angle_metrics.py anglecheck.json | angle_a.json | angle_b.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Auditoria ANGLE FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
