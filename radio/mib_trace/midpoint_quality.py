# SPDX-License-Identifier: AGPL-3.0-or-later
"""Calidad de las asignaciones MIDPOINT con una sola admision para todos los contrastes."""
from dataclasses import replace
from pathlib import Path
import sys

from confirmhold_metrics import result
from gain_quality import ARMS, FIELDS, center, fmt
from margin_host import require
import midpoint_effect
import midpoint_scope as host
import midpoint_temporal
from truth_metrics import ERRORS, RV
import twin_metrics as reader
import twin_quality as quality
import twin_sessions as sessions


def load(paths):
    """Reproduce la admision conjunta y conserva la posicion original de cada intento."""
    names = tuple(p.name for p in paths)
    technical = names == (host.CONTROL,)
    require(technical or (names == host.SERIES and paths[0].resolve() == paths[1].with_name(names[0]).resolve()),
            'se requiere el control solo o ambos bloques MIDPOINT en orden y en la misma carpeta')
    if technical:
        inputs = (reader.read_series(paths[0]),)
        intact = not inputs[0][1]
    else:
        inputs, intact = reader.evaluate(paths[-1])
    blocks = []
    for name, (data, invalid) in zip(names, inputs, strict=True):
        order = host.OUTPUTS[name]
        require(data['order'] == order and set(invalid) <= set(range(len(order))),
                'orden o indices de exclusion incompatibles')
        print('archivo', name, 'imagen', data['sha256'])
        series = data['sessions']
        block = tuple(quality.analyze(name, i, series[i] if i < len(series) else None, invalid.get(i))
                      for i in range(len(order)))
        blocks.append(block)
    require(intact == all(s.reason is None for block in blocks for s in block),
            'integridad MIDPOINT contradictoria')
    return technical, blocks, intact


def by_order(s, order):
    """Filtra una vista de las mismas mediciones sin recalcular ni mezclar estratos."""
    require(order in reader.ORDERS, 'orden MIDPOINT desconocido')
    return replace(s, positions=tuple(p for p in s.positions if p.order == order),
                   readings=tuple(r for r in s.readings if r.key[-1] == order),
                   controls=tuple(r for r in s.controls if r.key[-1] == order),
                   strata={k: tuple(t for t in group if t.key[-1] == order)
                           for k, group in s.strata.items()})


def describe(label, group, technical, phase=None, contrast=True):
    """La fase existe en el plan. Solo una asignacion aporta RV y mediciones."""
    if phase is not None:
        label += f'/F{phase}/RV{RV[phase]}'
        group = [s for s in group if any(p.phase == phase for p in s.positions)]
    quality.coverage(label, group, phase)
    rows = [r for s in group for r in s.readings if phase is None or r.key[0] == phase]
    for key in ('comparaciones', *reader.CLASSES):
        subset = rows if key == 'comparaciones' else [r for r in rows if r.observation.outcome == key]
        print('potencia', label, key, 'fiables', len(subset), 'medianas inicial final',
              fmt(center(r.observation.initial for r in subset)), fmt(center(r.observation.final for r in subset)))
    if not technical and contrast:
        for target in quality.TARGETS:
            quality.contrast(label, group, phase, target)


def breakdown(label, group, technical):
    """Publica cada clase por fase y orden aun si faltan todas sus asignaciones."""
    phases = sorted({p.phase for s in group for p in s.positions})
    describe(label, group, technical)
    for phase in phases:
        describe(label, group, technical, phase)
    for order in reader.ORDERS:
        ordered = [by_order(s, order) for s in group]
        name = label + '/' + order
        describe(name, ordered, technical)
        for phase in phases:
            describe(name, ordered, technical, phase, contrast=False)


def compare_sessions(blocks, all_sessions, intact):
    """Los cruces y los vecinos usan los mismos reinicios que la tabla de calidad."""
    print('MIDPOINT sesiones principales. Control tecnico previo excluido. Sin identidades.')
    print('Medianas y diferencias en orden', *sessions.INDICATORS)
    print('Distancias de vecinos en escala de 0 a 1. Sin imputar medianas de estratos ausentes.')
    for s in all_sessions:
        sessions.describe_session(s)
    eligible = [s for s in all_sessions if s.reason is None]
    require(len(all_sessions) == reader.RESETS and intact == (len(eligible) == reader.RESETS),
            'reinicios MIDPOINT incompletos')
    if not intact:
        print('Contraste completo sin evaluar. Descripcion de reinicios y cruces admitidos.')
    for arm in ARMS:
        hits = [sum(sessions.accepted(r, arm) for r in s.readings) for s in eligible]
        clean = sum(n == len(s.readings) > 0 for s, n in zip(eligible, hits, strict=True))
        print(arm, 'reinicios admitidos', len(eligible), 'sin fallos con asignacion', clean,
              'con 80 aceptaciones', hits.count(reader.COMPARISONS))
        sessions.describe_contrasts(blocks, arm)
        sessions.describe_neighbors(eligible, arm)
    print('Las ordenaciones comparten lecturas y cada tabla de vecinos forma parejas disjuntas.')
    print('Integridad para sesiones MIDPOINT', result(intact), f'{len(eligible)}/{reader.RESETS}')


def report(paths):
    """El control queda fuera de toda asociacion y los vetos no se reemplazan."""
    paths = tuple(map(Path, paths))
    with host.scope():
        technical, blocks, intact = load(paths)
        print('MIDPOINT control tecnico fuera del contraste' if technical else 'MIDPOINT diagnostico descriptivo')
        print('Orden de medianas y ternas', *FIELDS)
        print('C T P11B D L en unidades de 0.0001. Dispersion previa al peso, distinta de EVM.')
        print('L pondera D0B y D1B por componentes. Potencias y pilotos comunes antes de ponderar.')
        print('Ceros y recortes por metodo antes de acumular. Cola por lectura. R solo si definida.')
        print('RV solo con asignacion. UW y WU indican el orden. En identidad se repite el primero.')
        if not technical:
            print('Izquierda y derecha son acierto y fallo del metodo o bien 01 y 10 en ese orden.')
            print('Ternas favorable/empate/contrario. Acierto con T P11B C R mayores y D L menores.')
            print('01 con T P11B C R menores y D L mayores. Pfin/Pini solo mayor/igual/menor.')
            print('Medio punto por empate. Igual peso por estrato mixto y luego por reinicio comparable.')
            print('En los cruces por metodo una R ausente en las clases impide puntuar R en ese reinicio.')
            print('T11_L separa empates. Fraccion L calculada con medias de proporciones.')
        for path, block in zip(paths, blocks, strict=True):
            for s in block:
                quality.detail(s)
                breakdown(s.name, [s], technical)
            describe(path.stem, block, technical)
        if technical:
            print('Control tecnico MIDPOINT', result(intact), 'sin dictamen de asociacion')
            return intact
        all_sessions = [s for block in blocks for s in block]
        for mode in reader.MODES:
            describe(f'modo{mode}', [s for s in all_sessions if s.mode == mode], False)
        breakdown('ambos', all_sessions, False)
        compare_sessions(blocks, all_sessions, intact)
        midpoint_temporal.report(all_sessions)
        midpoint_effect.report(all_sessions)
        valid = sum(s.reason is None for s in all_sessions)
        print('Integridad para calidad MIDPOINT', result(intact), f'{valid}/{len(all_sessions)}')
        print('Descriptivo. Sin inferencia de independencia, continuidad a 40 ms ni seleccion.')
        return intact


def self_test():
    """Mantiene todas las entradas y salidas de prueba en memoria."""
    import unittest
    import midpoint_quality_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(midpoint_quality_test)
    require(suite.countTestCases() > 0, 'sin pruebas de calidad MIDPOINT')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) not in (1, 2):
        sys.exit('midpoint_quality.py --self-test | midpointcheck.json | midpoint_a.json midpoint_b.json')
    try:
        ok = self_test() if args == ['--self-test'] else report(args)
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Diagnostico MIDPOINT no verificable.',
              exc if isinstance(exc, ValueError) else 'Revisar los registros locales.')
        sys.exit(2)
