# SPDX-License-Identifier: AGPL-3.0-or-later
"""Separa la integridad, los intervalos observados y la continuidad en CONFIRMHOLD."""
from collections import Counter
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path
from statistics import median
import sys

from boundary_metrics import load as read_json
import confirmhold_host as host
from confirmhold_host import CALIBRATION, ORDER, SLOTS, validate
from margin_host import require
from truth_metrics import ERRORS, LIMIT

RESETS = len(ORDER)
ACTIVE = SLOTS - CALIBRATION
WIDTH = 8
BLOCKS = ACTIVE // WIDTH
MOVING = ACTIVE - WIDTH + 1
PAIRS = ACTIVE // 2
INTERNAL = ACTIVE - 1


def read_series(path):
    """Revalida las dos fases previas y conserva sus rondas originales para detectar copias."""
    path = Path(path)
    require(path.name == host.SERIES, 'archivo CONFIRMHOLD desconocido')
    host.selection(path)
    prior = set()
    for name in (host.prior.CONTROL, host.prior.SERIES):
        for row in read_json(path.with_name(name))['sessions']:
            prior.add(tuple(row['transport']['packets'][:host.prior.SLOTS]))
    data = read_json(path)
    require(isinstance(data, dict) and data.get('order') == ORDER, 'orden CONFIRMHOLD incorrecto')
    host.check_image(data.get('sha256'))
    rows = data.get('sessions')
    require(isinstance(rows, list) and len(rows) <= RESETS, 'serie CONFIRMHOLD inesperada')
    # Las dos copias deben ser iguales. El prefijo de 96 detecta un barrido anterior
    # ampliado con ocho posiciones. Entre reinicios de HOLD se compara la ronda entera.
    seen, repeated = set(), set()
    for i, row in enumerate(rows):
        if not isinstance(row, dict) or not isinstance(row.get('transport'), dict):
            continue
        packets = row['transport'].get('packets')
        if not isinstance(packets, list) or len(packets) < SLOTS or not all(type(p) is str for p in packets):
            continue
        sweep = tuple(packets[:SLOTS])
        if sweep[:host.prior.SLOTS] in prior or sweep in seen:
            repeated.add(i)
        seen.add(sweep)
    return data, repeated


def load(path):
    """Los diagnosticos externos validan ademas cada fila en su posicion original."""
    data, repeated = read_series(path)
    require(not repeated, 'barrido Y1 ya utilizado')
    return data


@dataclass(frozen=True)
class Interval:
    """La malla reconstruida es descriptiva y nunca sustituye al tiempo real."""
    step: int
    dt: int
    grid: int

    @property
    def valid(self):
        """Incluso un solo ciclo de exceso impide cumplir la meta."""
        return type(self.step) is int and self.step == 2 and type(self.dt) is int and 0 < self.dt <= LIMIT


def intervals(ph):
    """Los siete primeros intervalos y la transicion no pertenecen al tramo de 95."""
    require(len(ph) == SLOTS, 'longitud PH incompatible')
    all_times = [Interval(b['step'], b['dt'], b['dt'] + b['offset'] - a['offset'])
                 for a, b in zip(ph, ph[1:])]
    return all_times[:CALIBRATION-1], all_times[CALIBRATION-1:CALIBRATION], all_times[CALIBRATION:]


@dataclass(frozen=True)
class Continuity:
    """Las ventanas moviles se informan pero solo deciden los bloques fijos y la racha."""
    fixed: tuple
    moving: tuple
    longest: int

    @property
    def covered(self):
        """Cada bloque fijo debe contener alguna aceptacion estricta."""
        return len(self.fixed) == BLOCKS and all(self.fixed)

    @property
    def passed(self):
        """La racha limite de ocho puede cruzar la frontera entre dos bloques."""
        return self.covered and self.longest <= WIDTH


def continuity(values):
    """Mantiene en las rachas todas las ausencias y ambos extremos del barrido."""
    require(len(values) == ACTIVE and all(type(v) is int and v in (0, 1) for v in values),
            'serie de aceptaciones incompleta')
    moving = tuple(sum(values[i:i+WIDTH]) for i in range(MOVING))
    longest = max((sum(1 for _ in run) for hit, run in groupby(values) if not hit), default=0)
    return Continuity(moving[::WIDTH], moving, longest)


def pairs(row):
    """Una pareja cuenta una sola vez aunque se acepten las dos lecturas."""
    c = Counter()
    for i in range(CALIBRATION, SLOTS, 2):
        a, b = row['join'][i:i+2]
        first, second = a['accepted'], b['accepted']
        c.update(previstas=1, acierto=int(first or second), primera=first,
                 solo_segunda=int(not first and second and not b['used']),
                 rescate=second*b['used'], ambas=first*second, fallida=int(not (first or second)),
                 sumas=b['used'], fiables=a['trust']+b['trust'], ausentes=2-a['trust']-b['trust'])
    require(c['previstas'] == PAIRS == c['acierto'] + c['fallida']
            and c['acierto'] == c['primera'] + c['solo_segunda'] + c['rescate']
            and c['fiables'] + c['ausentes'] == ACTIVE, 'totales de parejas incoherentes')
    return c


def result(ok):
    """Usa etiquetas uniformes para cada criterio de aceptacion."""
    return 'PASS' if ok else 'FAIL'


def describe_times(label, times, expected):
    """Compara pasos y ciclos por separado y expresa la deriva acumulada en ciclos."""
    observed = [x.dt for x in times]
    grid = [x.grid for x in times]
    within = sum(x.valid for x in times)
    print(label, 'pasos', dict(Counter(x.step for x in times)), 'validos', f'{within}/{expected}',
          'medidos', len(times), 'excesos', dict(Counter(t-LIMIT for t in observed if t > LIMIT)))
    if observed:
        print(label, 'ciclos min mediana max', (min(observed), median(observed), max(observed)),
              'malla', (min(grid), median(grid), max(grid)),
              'deriva acumulada frente a 40 ms real malla', sum(observed)-len(times)*LIMIT,
              sum(grid)-len(times)*LIMIT, 'cambio de anticipo', sum(grid)-sum(observed))
    return within == len(times) == expected


def describe(row, counts, groups, totals):
    """Informa el desenlace y el tiempo por sesion sin usar la calibracion como evidencia B."""
    i = row['index']
    cal = row['join'][:CALIBRATION]
    hits = [j['accepted'] for j in row['join'][CALIBRATION:]]
    c = pairs(row)
    windows = continuity(hits)
    startup, transition, internal = intervals(row['ph'])
    print('sesion', i, 'validada', dict(counts), 'calibracion total fiables aceptadas',
          len(cal), sum(j['trust'] for j in cal), sum(j['accepted'] for j in cal))
    print('sesion', i, 'parejas', dict(c), 'aceptaciones', f'{sum(hits)}/{ACTIVE}')
    print('iniciales y entrada por separado en pasos ciclos malla', startup, transition)
    on_time = describe_times('B', internal, INTERNAL)
    for pos, t in enumerate(startup + transition + internal, 1):
        if not t.valid:
            print('anomalia sesion', i, 'PH', pos-1, pos, 'pasos', t.step, 'dt', t.dt,
                  'dt menos limite', t.dt-LIMIT, 'variacion anticipo', t.grid-t.dt, 'malla', t.grid)
    fixed = sum(map(bool, windows.fixed))
    moving = sum(map(bool, windows.moving))
    print('sesion', i, 'bloques', f'{fixed}/{BLOCKS}', windows.fixed,
          'moviles', f'{moving}/{MOVING}', 'inicio sin acierto en B desde 1',
          [k+1 for k, n in enumerate(windows.moving) if not n], 'racha maxima', windows.longest)
    print('sesion', i, '40 ms', result(on_time), 'bloques', result(windows.covered),
          'racha', result(windows.longest <= WIDTH), 'continuidad', result(windows.passed))
    for group, times in zip(groups, (startup, transition, internal), strict=True):
        group.extend(times)
    totals.update(c)
    totals.update(aceptadas=sum(hits), bloques=fixed, moviles=moving, continuidad=int(windows.passed),
                  rachas=int(windows.longest <= WIDTH))


def audit(data, repeated):
    """Retiene los cuatro denominadores incluso cuando falta un intento completo."""
    require((RESETS, ACTIVE, PAIRS, INTERNAL, BLOCKS, MOVING, LIMIT) == (4, 96, 48, 95, 12, 89, 9600000),
            'criterios de continuidad incorrectos')
    rows = data['sessions']
    coverage, totals = Counter(), Counter()
    groups = ([], [], [])
    valid = 0
    print('Seleccion previa CONFIRM PASS. SHA256 confirmhold.bin', data['sha256'])
    for i in range(RESETS):
        try:
            require(i < len(rows), 'sin iniciar')
            require(i not in repeated, 'barrido Y1 ya utilizado')
            row = rows[i]
            counts = validate(row, i)
            describe(row, counts, groups, totals)
        except ERRORS as exc:
            reason = str(exc) if isinstance(exc, ValueError) else 'registro no verificable'
            print('sesion', i+1, 'FAIL', reason, 'sin verificar', PAIRS, 'parejas y', INTERNAL, 'intervalos')
            continue
        valid += 1
        coverage.update(counts)
    n = SLOTS * RESETS
    expected = Counter(Y1=2*n, SF5=n, SF6=n, PROBE=4*RESETS, pares=PAIRS*RESETS)
    intact = valid == RESETS and coverage == expected
    print('Cobertura validada', *(f'{k} {coverage[k]}/{v}' for k, v in expected.items()))
    print('Integridad CONFIRMHOLD', result(intact), f'{valid}/{RESETS}')
    print('Parejas verificadas', dict(totals), 'sin verificar', PAIRS*(RESETS-valid))
    describe_times('Calibracion', groups[0], RESETS*(CALIBRATION-1))
    describe_times('Entrada B', groups[1], RESETS)
    on_time = describe_times('Interior B', groups[2], RESETS*INTERNAL)
    continued = totals['continuidad'] == RESETS
    print('Objetivo 40 ms en B', result(on_time), 'limite en ciclos', LIMIT)
    print('Bloques', f"{totals['bloques']}/{RESETS*BLOCKS}", 'moviles', f"{totals['moviles']}/{RESETS*MOVING}",
          'rachas dentro del limite', f"{totals['rachas']}/{RESETS}")
    print('Continuidad por reinicio', result(continued), f"{totals['continuidad']}/{RESETS}")
    passed = intact and on_time and continued
    print('CONFIRMHOLD', result(passed))
    return passed


def report(path):
    """Comprueba la procedencia de cada conjunto antes de emitir el dictamen."""
    return audit(*read_series(path))


def self_test():
    """Ejecuta ensayos reproducibles en memoria sin archivos de registro ni dispositivos."""
    import unittest
    import confirmhold_reader_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(confirmhold_reader_test)
    require(suite.countTestCases() > 0, 'sin pruebas de CONFIRMHOLD')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('confirmhold_metrics.py confirmhold.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Auditoria CONFIRMHOLD FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
