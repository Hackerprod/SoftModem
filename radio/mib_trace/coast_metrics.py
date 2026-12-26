# SPDX-License-Identifier: AGPL-3.0-or-later
"""Separa calendario, presencia, calidad y evidencia de repeticion en COAST."""
from collections import Counter
from itertools import product
from pathlib import Path
import sys
from typing import NamedTuple

import coast_host as host
from coast_scope import (CALIBRATION, CONTROL, HISTORY, INVERSIONS, ORDER, OUTPUTS, PAIRS,
                         SERIES, SLOTS, check_control, evaluate, geometry, history, inspect,
                         load, prerequisites, read_series)
import coast_wire as wire
from confirmhold_metrics import intervals, result
from margin_host import require
from midpoint_metrics import describe_geometry, spread
from truth_metrics import ERRORS, LIMIT
from twin_metrics import (CLASSES, COMPARISONS, IDENTITIES, MIN_COUNT, MIN_MAGNITUDE,
                          MODES, PHASES, RESETS, TOTAL, ZONES, describe_times, ratio)

ORDERS = ('AB', 'BA')


class Position(NamedTuple):
    """Cada indice pertenece al plan incluso con veto o sin adquisicion."""
    block: str
    index: int
    mode: int
    phase: int
    order: str
    identity: bool
    status: str
    value: wire.Observation | None


def positions(name, i, row, reason):
    """Incluye inicios naturalmente iguales en el calendario de las 80 comparaciones."""
    mode, inv = int(OUTPUTS[name][i]), int(INVERSIONS[name][i])
    values = wire.unpack(row) if reason is None else [None]*(SLOTS-CALIBRATION)
    rows = []
    for t, x in enumerate(values):
        j, h = divmod(t, 2)
        ident, first = wire.identity(j), wire.b_first(j, inv, h)
        phase = 2*(mode-2) + 4*h
        if x is None:
            status = 'sin_verificar' if row is None else 'excluida'
        else:
            require((x.identity, x.b_first, x.a.phase) == (ident, first, phase), 'plan COAST incompatible')
            status = 'identica' if ident else x.outcome
        rows.append(Position(name, i+1, mode, phase, ORDERS[first], ident, status, x))
    return rows


def tally(rows):
    """Una ausencia verificada no es agotamiento y un veto no equivale a dos fallos."""
    totals = Counter()
    for r in rows:
        p = 'id_' if r.identity else ''
        totals[p+'previstas'] += 1
        totals[p+r.status] += 1
        x = r.value
        if x is None:
            continue
        a, b = x.a, x.b
        totals[p+'verificadas'] += 1
        totals[p+'aplicadas'] += x.applied
        totals[p+'cambiadas'] += x.changed
        totals[p+'iguales'] += not x.changed
        totals[p+'detectadas'] += x.lock
        totals[p+'sin_antecedente'] += not x.lock and x.previous is None
        totals[p+'delta_cero'] += x.applied and not x.changed
        totals[p+'ambas'] += a.grant and b.grant
        totals[p+'solo_A'] += a.grant and not b.grant
        totals[p+'solo_B'] += b.grant and not a.grant
        totals[p+'ninguna'] += not a.grant and not b.grant
        totals[p+'ausente_A'] += not a.grant
        totals[p+'ausente_B'] += not b.grant
        totals[p+'agotada_A'] += a.code == wire.EXHAUSTED
        totals[p+'agotada_B'] += b.code == wire.EXHAUSTED
        totals[p+'calidad'] += x.same_geometry
        totals[p+'distinta'] += a.grant and b.grant and not x.same_geometry
        totals[p+'mascaras_distintas'] += a.mask != b.mask
        totals[p+'A'] += a.accepted
        totals[p+'B'] += b.accepted
        if a.grant or b.grant:
            totals[p+('temporal' if x.arena else 'propia')] += 1
        if not r.identity and x.same_geometry:
            totals['calidad_'+r.status] += 1
    for p in ('', 'id_'):
        require(totals[p+'verificadas'] + totals[p+'excluida'] + totals[p+'sin_verificar']
                == totals[p+'previstas']
                and totals[p+'ambas'] == totals[p+'calidad'] + totals[p+'distinta']
                and totals[p+'verificadas'] == sum(totals[p+k] for k in ('ambas', 'solo_A', 'solo_B', 'ninguna')),
                'denominadores COAST incoherentes')
        for arm in ('A', 'B'):
            require(totals[p+arm] + totals[p+'agotada_'+arm] + totals[p+'ausente_'+arm]
                    == totals[p+'verificadas'], 'estado COAST incompatible con su denominador')
    require(sum(totals[k] for k in CLASSES) == totals['verificadas']
            and totals['id_identica'] == totals['id_verificadas']
            and totals['A'] == totals['11'] + totals['10'] and totals['B'] == totals['11'] + totals['01'],
            'clases COAST incompatibles con las decisiones')
    totals['saldo'] = totals['01'] - totals['10']
    return totals


def grouped(rows):
    """Conserva las celdas previstas incluso si no aportan ninguna observacion."""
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
            require(key in group, 'posicion ajena al plan COAST')
            group[key].append(r)
    return groups


def direction(rows):
    """Un empate agregado impide declarar un signo repetido aunque se alcance la magnitud."""
    counts = tally(rows)
    require(counts['previstas'] == counts['verificadas'] == TOTAL
            and counts['id_previstas'] == counts['id_verificadas'] == RESETS*IDENTITIES,
            'contraste COAST sin cobertura completa')
    groups = grouped(rows)
    for (name, index), values in groups['reinicios'].items():
        require(len(values) == SLOTS-CALIBRATION
                and {r.value.i for r in values} == set(range(CALIBRATION, SLOTS)),
                'cobertura por reinicio incompleta o duplicada')
        for r in values:
            x = r.value
            j, h = divmod(x.i-CALIBRATION, 2)
            mode, inv = int(OUTPUTS[name][index-1]), int(INVERSIONS[name][index-1])
            require(r.mode == mode and r.phase == x.a.phase == 2*(mode-2)+4*h
                    and r.order == ORDERS[x.b_first] == ORDERS[wire.b_first(j, inv, h)]
                    and r.identity == x.identity == wire.identity(j)
                    and r.status == ('identica' if r.identity else x.outcome), 'plan COAST alterado')
    balances = {name: tuple(tally(v)['saldo'] for v in group.values()) for name, group in groups.items()}
    sign = 0
    for candidate in (-1, 1):
        if (sum(x*candidate > 0 for x in balances['reinicios']) >= MIN_COUNT
                and all(x*candidate > 0 for k, values in balances.items() if k != 'reinicios' for x in values)):
            sign = candidate
    return sign, abs(counts['saldo']) >= MIN_MAGNITUDE, balances


def describe(label, rows):
    """Muestra los denominadores de calendario y de calidad sin mezclar las identidades."""
    n = tally(rows)
    print(label, 'calendario', f"{n['verificadas']}/{n['previstas']}", 'excluidas', n['excluida'],
          'sin verificar', n['sin_verificar'], 'identidades', f"{n['id_verificadas']}/{n['id_previstas']}",
          'con asignacion', n['id_ambas'], 'aceptadas', n['id_A'], 'sin asignacion', n['id_ninguna'])
    print(label, *(f'{k} {n[k]}' for k in CLASSES), 'saldo', n['saldo'],
          'recuperaciones', ratio(n['01'], n['00']+n['01']), 'perdidas', ratio(n['10'], n['11']+n['10']))
    for arm in ('A', 'B'):
        print(label, arm, 'aciertos verificados sobre previstas', f"{n[arm]}/{n['previstas']}",
              'sobre admitidas', ratio(n[arm], n['verificadas']), 'sobre asignaciones',
              ratio(n[arm], n[arm]+n['agotada_'+arm]), 'agotamientos', n['agotada_'+arm],
              'ausencias', n['ausente_'+arm])
    print(label, 'detecciones', n['detectadas'], 'sin deteccion ni antecedente', n['sin_antecedente'],
          'aplicadas con delta cero', n['delta_cero'])
    print(label, 'aplicadas', n['aplicadas'], 'cambios', n['cambiadas'], 'iguales naturales', n['iguales'],
          'doble asignacion', n['ambas'], 'solo A', n['solo_A'], 'solo B', n['solo_B'], 'ninguna', n['ninguna'],
          'mascaras distintas', n['mascaras_distintas'], 'geometria distinta', n['distinta'],
          'temporal propia', n['temporal'], n['propia'])
    print(label, 'calidad doble asignacion igual geometria', n['calidad'],
          *(f"{k} {n['calidad_'+k]}" for k in CLASSES))


def diagnostic(label, row):
    """Informa las copias recibidas y los codigos de error sin acreditar ninguna decision."""
    if not isinstance(row, dict):
        return
    for tag, key in (('C1', 'coast'), ('Y1', 'transport')):
        data = row.get(key)
        if isinstance(data, dict) and isinstance(data.get('packets'), list):
            print(label, tag, 'recibidos', len(data['packets']), 'cierre', data.get('count'),
                  'errores', data.get('err'), 'danados', data.get('damaged', 0))
    try:
        packets = wire.packets(row, diagnostic=True)
    except ERRORS:
        print(label, 'C1 y enlaces sin verificar')
    else:
        failed = []
        for j, raw in enumerate(packets):
            for h in (0, 1):
                state = raw[65+h]
                if raw[8+28*h+27] & wire.ERROR or max(state & 15, state >> 4) > wire.EXHAUSTED:
                    failed.append((CALIBRATION+2*j+h, state & 15, state >> 4))
        print(label, 'PH y estados A B con error declarado', failed)
    try:
        host.grid_period(row['ph'])
    except ERRORS:
        print(label, 'calendario sin verificar')


def session(name, i, row, reason, coverage, times):
    """Retiene el motivo del veto y publica los conteos de cada reinicio valido."""
    label = f'{name} sesion {i+1} modo {OUTPUTS[name][i]} inv {INVERSIONS[name][i]}'
    readings = positions(name, i, row, reason)
    if reason is not None:
        print(label, 'FAIL', reason, 'estado', row.get('status') if isinstance(row, dict) else None)
        diagnostic(label, row)
    else:
        counts = host.validate(row, i, name)
        coverage.update(counts)
        cal = row['join'][:CALIBRATION]
        print(label, 'integridad PASS', dict(counts), 'calibracion fiables aciertos sumas',
              *(sum(j[k] for j in cal) for k in ('trust', 'accepted', 'used')),
              'alt maximo', max(p['alt'] for p in row['probe']))
        print(label, 'CRC y UPER de A con calibracion', row['si']['si_crc'], row['full']['status0'],
              'sobre asignaciones', row['si']['grants'], 'HYP solo A misma epoca y cambio',
              row['hyp']['h8'], row['hyp']['h6'], 'sin distinguir una o dos vueltas')
        print(label, 'pasos', sum(p['step'] for p in row['ph']), 'saltos', row['grid']['skips'],
              'ciclos DUAL', row['dual']['total'], 'sobre 40 ms', row['dual']['above'],
              'periodo abierto en ciclos', *map(str, host.grid_period(row['ph'])))
        for zone, group, series, step in zip(ZONES, intervals(row['ph']), times, (2, 6, 6), strict=True):
            describe_times(f'{label} {zone}', group, len(group), step)
            series.extend(group)
    describe(label, readings)
    return readings


def verdict(rows):
    """El saldo principal usa siempre el total planificado y excluye las identidades."""
    sign, magnitude, balances = direction(rows)
    for key, values in balances.items():
        print('Saldos', key, values)
    print('Apoyo positivo negativo empates',
          *(sum((x > 0)-(x < 0) == s for x in balances['reinicios']) for s in (1, -1, 0)),
          'minimo', MIN_COUNT)
    print('Direccion', {1: 'repetida a favor de B', -1: 'repetida a favor de A', 0: 'inconsistente'}[sign])
    print('Magnitud absoluta', abs(tally(rows)['saldo']), 'de', TOTAL,
          'alcanza', f'{MIN_MAGNITUDE}/{TOTAL}', result(magnitude), 'lecturas dependientes')


@host.scope()
def report(path):
    """Solo una auditoria integra de los dos bloques habilita direccion y magnitud."""
    path = Path(path)
    joint = path.name == SERIES[1]
    if joint:
        names = SERIES
        blocks, intact = evaluate(path)
    else:
        names, blocks = (path.name,), (read_series(path),)
        intact = not blocks[0][1]
    technical = path.name == CONTROL
    total = sum(len(OUTPUTS[name]) for name in names)
    coverage, times, rows = Counter(), ([], [], []), []
    admitted, excluded = [], []
    print('Historicos Y1 verificados 22 archivos', HISTORY[96], 'prefijos de 96 y', HISTORY[SLOTS],
          'barridos de 104. Se conserva el veto PROBE PACED A2.')
    print('Control tecnico fuera del contraste' if technical else 'Control tecnico previo PASS')
    for name, (data, invalid) in zip(names, blocks, strict=True):
        print('COAST', name, 'orden', data['order'], 'inversion', INVERSIONS[name], 'SHA256', data['sha256'])
        current = []
        for i in range(len(data['order'])):
            row = data['sessions'][i] if i < len(data['sessions']) else None
            reason = invalid.get(i)
            try:
                windows = geometry(row)
            except ValueError:
                require(reason is not None, 'geometria de sesion admitida no verificable')
                windows = ()
            (admitted if reason is None else excluded).extend(windows)
            describe_geometry(f'{name} sesion {i+1} A', windows, SLOTS)
            current.extend(session(name, i, row, reason, coverage, times))
        rows.extend(current)
        describe(name, current)
        for mode in MODES:
            describe(f'{name} modo {mode}', [r for r in current if r.mode == mode])
    for label, keys, field in (('modo', MODES, 'mode'), ('fase', PHASES, 'phase'), ('orden', ORDERS, 'order')):
        for key in keys:
            describe(f'{label} {key}', [r for r in rows if getattr(r, field) == key])
    describe('Total', rows)
    n = total*SLOTS
    expected = dict(Y1=2*n, C1=wire.COPIES*total, SF5=n, SF6=n, PROBE=4*total,
                    pares=PAIRS*total, celdas=16*total)
    valid = total - sum(len(invalid) for _, invalid in blocks)
    intact = intact and valid == total and len(admitted) == n and all(coverage[k] == v for k, v in expected.items())
    describe_geometry('Total observado A', admitted+excluded, n)
    describe_geometry('Total admitido A', admitted, valid*SLOTS)
    if valid < total:
        describe_geometry('Total fuera de admision A', excluded, (total-valid)*SLOTS)
    print('Inicios B admitidos min mediana max', *spread(r.value.b.start for r in rows if r.value))
    print('Cobertura validada', *(f'{k} {coverage[k]}/{v}' for k, v in expected.items()))
    print('Integridad COAST', result(intact), f'{valid}/{total}', 'vetos o ausencias', total-valid)
    for zone, group, size, step in zip(ZONES, times, (CALIBRATION-1, 1, SLOTS-CALIBRATION-1),
                                       (2, 6, 6), strict=True):
        describe_times(zone, group, total*size, step)
    print('Calendario verificado', f'{sum(map(len,times))}/{total*(SLOTS-1)}',
          'PH8 a PH103 nominal 11.4 s por reinicio, 96/286 oportunidades de 40 ms, 190 sin observar')
    print('Sin dictamen de continuidad a 40 ms ni seleccion de variante. Limite de 40 ms', LIMIT)
    if technical:
        print('Control tecnico COAST', result(intact))
    elif not joint:
        print('Bloque A', result(intact), 'B sigue previsto incluso con vetos en A')
    elif not intact:
        print('Direccion y magnitud sin evaluar por cobertura o integridad')
    else:
        verdict(rows)
    return intact


def self_test():
    """Ejecuta solo documentos sinteticos y lineas de prueba sin abrir un puerto."""
    import unittest
    import coast_reader_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(coast_reader_test)
    require(suite.countTestCases() > 0, 'sin pruebas de COAST')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('coast_metrics.py coastcheck.json | coast_a.json | coast_b.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Auditoria COAST FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
