# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita BOUNDARY sin mezclar los controles con la serie de ocho reinicios."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import sys

import boundary_host as host
import trclose_host
import truth_metrics as truth
from margin_host import require

CONTROL = 'boundarycheck.json'
SERIES = 'boundary.json'
FLAGS = ('reserva', 'LATE', 'espacio', 'alineacion4', 'alineacion8')
INDICATORS = tuple(name for _, zone in truth.ZONES for name in zone.split('/'))


def averages(rows):
    """Cada fila comparable aporta el mismo peso a cada indicador."""
    return tuple(truth.average(column) for column in zip(*rows, strict=True)) if rows else None


def vote(name, low, high):
    """El primer indicador corresponde a la lectura con menor tasa de errores."""
    if low == high:
        return Fraction(1, 2)
    return Fraction(int(low > high if name.startswith('T') else low < high))


def same_class(readings, outcome):
    """Compara tasas distintas dentro del mismo estrato y del mismo desenlace."""
    groups = defaultdict(list)
    for reading in readings:
        if reading.outcome == outcome and reading.rate is not None:
            groups[reading.label].append(reading)
    pairs, scores = 0, []
    for group in groups.values():
        votes = []
        for low, high in combinations(sorted(group, key=lambda r: r.rate), 2):
            if low.rate == high.rate:
                continue
            # Un empate de T no anula el voto de D ni viceversa.
            votes.append(tuple(vote(*item) for item in zip(INDICATORS, low.quality, high.quality,
                                                           strict=True)))
        if votes:
            pairs += len(votes)
            scores.append(averages(votes))
    return pairs, len(scores), averages(scores)


def report_same_class(sessions):
    """Resume por brazo y clase sin conceder mas peso a los reinicios con mas cruces."""
    print('Diagnostico descriptivo entre lecturas de la misma clase. Sin efecto en el dictamen.')
    print('sesion brazo clase cruces estratos sesiones_comparables', *INDICATORS)
    for arm, method in enumerate('AB'):
        for outcome in truth.REFERENCES:
            scores = []
            pairs = strata = 0
            for index, arms in enumerate(sessions, 1):
                n, groups, values = same_class(arms[arm] if arms else [], outcome)
                pairs += n
                strata += groups
                if values is not None:
                    scores.append(values)
                print(index, method, outcome, n, groups, int(values is not None),
                      *map(truth.number, values or [None] * len(INDICATORS)))
            print('total', method, outcome, pairs, strata, f'{len(scores)}/{len(sessions)}',
                  *map(truth.number, averages(scores) or [None] * len(INDICATORS)))


def report_reservation(row, index):
    """Conserva los indicadores observados aun si despues se rechaza el barrido."""
    bnd = row.get('boundary')
    if not host.valid_indicators(bnd):
        print('BND', index + 1, 'N/D')
        return
    for key in ('begin', 'finish'):
        mask = bnd[key]
        print('BND', index + 1, key, mask, 'ready', bool(bnd['ready']),
              *(f'{name}={bool(mask & (1 << i))}' for i, name in enumerate(FLAGS)))


def audit(data, control, seen):
    """Revalida todos los intentos y excluye de la estimacion las copias de otro barrido."""
    order = trclose_host.ORDER if control else host.ORDER
    resets = len(order)
    require(data['order'] == order, 'orden BOUNDARY incorrecto')
    host.check_image(data['sha256'])
    rows = data['sessions']
    require(isinstance(rows, list) and len(rows) <= resets, 'serie BOUNDARY inesperada')
    print('Control de reserva' if control else 'Serie independiente', 'SHA256 boundary.bin', data['sha256'])
    total, ticks, sessions = Counter(), [], [None] * resets
    calls = cycles = peak = useful = 0
    masks = Counter()
    for i in range(resets):
        try:
            require(i < len(rows), 'sin iniciar')
            row = rows[i]
            report_reservation(row, i)
            host.audit_boundary(row)
            coverage, times, arms = truth.validate(row, i)
            sweep = tuple(row['transport']['packets'])
            require(sweep not in seen, 'barrido Y1 ya utilizado')
        except truth.ERRORS as exc:
            reason = 'sin iniciar' if i >= len(rows) else 'registro no verificable'
            print('sesion', i + 1, 'FAIL', exc if isinstance(exc, ValueError) else reason)
            continue
        seen.add(sweep)
        sessions[i] = arms
        total.update(coverage)
        ticks.extend(times)
        tr = row['truth']
        calls += tr['calls']
        cycles += tr['cycles']
        peak = max(peak, tr['peak'])
        signed = sum(r.rate is not None for arm in arms for r in arm)
        useful += signed > 0
        mask = row['boundary']['begin']
        masks[mask] += 1
        print('sesion', i + 1, 'validada', dict(coverage), 'referencias con signo', signed,
              'solo falla alineacion8', mask == 15, 'llamadas ciclos pico',
              tr['calls'], tr['cycles'], tr['peak'], truth.base.timing(times),
              'excesos ciclos', dict(truth.excess(times)))

    n = resets * host.SLOTS
    expected = Counter(TR1=resets * truth.GROUPS * len(truth.VERSIONS), pares=resets * len(truth.FIRST),
                       Y1=2 * n, SF5=n, SF6=n, PROBE=4 * resets, dt=n - resets)
    valid = sum(arms is not None for arms in sessions)
    intact = valid == resets and total == expected
    print('cobertura validada', *(f'{k} {total[k]}/{v}' for k, v in expected.items()))
    print('reservas verificadas', valid, 'solo falla alineacion8', masks[15], 'ambas alineaciones', masks[31])
    print('llamadas ciclos pico', calls, cycles, peak, 'ciclos por llamada',
          truth.number(Fraction(cycles, calls) if calls else None))
    print(truth.base.timing(ticks), 'limite en ciclos', truth.LIMIT,
          'excesos ciclos y frecuencia', dict(truth.excess(ticks)))
    within = sum(t <= truth.LIMIT for t in ticks)
    on_time = within == len(ticks) == expected['dt']
    print('Referencia interna condicionada a la decodificacion. No estima BER. Cruces dependientes.')
    orientation = truth.report_signs(sessions)
    print('Integridad BOUNDARY', 'PASS' if intact else 'FAIL', f'{valid}/{resets}')
    print('Reinicios con referencia util', f'{useful}/{resets}')
    print('Orientacion de directas verificadas', 'PASS' if orientation else 'FAIL')
    print('Objetivo 40 ms', 'PASS' if on_time else 'FAIL', 'dentro del limite',
          f"{within}/{expected['dt']}", 'medidos', len(ticks), 'excesos', len(ticks) - within)
    if control:
        # La meta temporal no forma parte de la habilitacion de la serie independiente.
        enabled = intact and useful == resets and orientation
        print('Control previo BOUNDARY', 'PASS' if enabled else 'FAIL')
        return enabled

    print('B principal, A descriptivo. T11/D11 principal, otros balances secundarios.')
    truth.report_method(sessions, 0)
    scores = truth.report_method(sessions, 1)
    positive = truth.decision(scores, intact, orientation)
    print('Contraste B rescatadas menos directas', 'PASS' if positive else 'FAIL', truth.summary(scores))
    report_same_class(sessions)
    return positive and on_time


def load(path):
    """Rechaza campos repetidos incluso en las fases de control."""
    return json.loads(path.read_text(encoding='utf8'), object_pairs_hook=truth.unique_fields)


def report(path):
    """Comprueba las fases en orden sin reutilizar sus contadores para la siguiente."""
    path = Path(path)
    require(path.name in (CONTROL, SERIES), 'archivo BOUNDARY desconocido')
    host.configure()
    require((host.ORDER, host.INVERSE, host.SLOTS, host.CALIBRATION,
             trclose_host.ORDER, trclose_host.INVERSE, truth.RESETS)
            == ('23232323', '00111100', 96, 8, '23', '00', 8), 'plan BOUNDARY incorrecto')
    require(trclose_host.report(path.with_name('trclose.json')) == 0, 'diagnostico de cierre incompatible')
    seen = set()
    if not audit(load(path.with_name(CONTROL)), True, seen):
        return False
    return path.name == CONTROL or audit(load(path), False, seen)


def self_test():
    """Verifica empates por indicador y ponderaciones desiguales sin leer capturas."""
    def sample(group, err, t, d, outcome='directa', zero=0):
        return truth.Reading(outcome, (group,), (t, d) * 3, 8, err, zero)

    readings = [sample(1, 1, 4, 4), sample(1, 2, 2, 4), sample(1, 2, 4, 6),
                sample(2, 1, 0, 4), sample(2, 2, 4, 0), sample(2, 0, 4, 4, zero=8),
                sample(2, 3, 0, 0, 'rescatada')]
    # Dos cruces en el primer estrato y uno en el segundo. El empate de e se descarta.
    pairs, strata, first = same_class(readings, 'directa')
    require((pairs, strata, first) == (3, 2, (Fraction(3, 8),) * 6), 'pesos por estrato')
    require(same_class(readings, 'rescatada') == (0, 0, None), 'clases sin comparables')
    second = same_class([sample(3, 2, 3, 4), sample(3, 1, 4, 3)], 'directa')[2]
    require(averages([first, second]) == (Fraction(11, 16),) * 6, 'pesos por sesion')
    require(same_class(readings[:2], 'directa')[2] == (1, Fraction(1, 2)) * 3, 'empate parcial')
    print('Diagnostico BOUNDARY en memoria PASS')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('boundary_metrics.py boundarycheck.json | boundary.json | --self-test')
    if sys.argv[1] == '--self-test':
        self_test()
        sys.exit(0)
    try:
        sys.exit(0 if report(sys.argv[1]) else 2)
    except (OSError, *truth.ERRORS) as exc:
        print('Auditoria BOUNDARY FAIL', exc)
        sys.exit(2)
