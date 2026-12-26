# SPDX-License-Identifier: AGPL-3.0-or-later
"""Desglose descriptivo de COAST por mitades, deteccion, cuarto y fase."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
from statistics import median
import sys

import coast_metrics as reader
import coast_wire as wire
from margin_host import require

GAP = (reader.SLOTS - reader.CALIBRATION) // 2
PLANNED = reader.COMPARISONS // 2
QUARTER = GAP // 2


def match(positions, row):
    """Empareja indices del mismo reinicio admitido antes de mirar las asignaciones."""
    require(len(positions) == 2*GAP, 'calendario temporal incompleto')
    pairs = []
    for i, (p, q) in enumerate(zip(positions[:GAP], positions[GAP:], strict=True), reader.CALIBRATION):
        x, y = p.value, q.value
        require(x is not None and y is not None and (x.i, y.i) == (i, i+GAP)
                and (p.block, p.index, p.phase, p.order, p.identity)
                == (q.block, q.index, q.phase, q.order, q.identity)
                and row['span'][x.i]['parity'] == row['span'][y.i]['parity'],
                'pareja temporal incompatible')
        if not p.identity:
            pairs.append((x, y))
    require(len(pairs) == PLANNED, 'numero de parejas incorrecto')
    return pairs


def dispersion(arm):
    """Conserva la fraccion exacta de las dos mitades en unidades de C1."""
    require(arm.grant, 'dispersion sin asignacion')
    return Fraction(arm.n0*arm.d0 + arm.n1*arm.d1, arm.n0 + arm.n1)


def compare(samples):
    """Cuenta el calendario y condiciona las diferencias a igual geometria entre lecturas."""
    n = Counter()
    t11, losses = [], []
    for x, y in samples:
        key = f'{int(x.accepted)}{int(y.accepted)}'
        n[key] += 1
        n['inicial'] += x.grant
        n['final'] += y.grant
        if not (x.grant and y.grant):
            continue
        n['ambas'] += 1
        if x.geometry != y.geometry:
            continue
        n['igual_'+key] += 1
        dt, dl = y.t11-x.t11, dispersion(y)-dispersion(x)
        t11.append(Fraction(dt, wire.SCALE))
        losses.append(dl/wire.SCALE)
        direction = y.accepted-x.accepted
        if direction:
            n['favor_T11'] += direction*dt > 0
            n['favor_L'] += direction*dl < 0
            n['empate_T11'] += dt == 0
            n['empate_L'] += dl == 0
    n['pares'], n['iguales'] = sum(n[k] for k in reader.CLASSES), len(t11)
    return n, median(t11) if t11 else None, median(losses) if losses else None


def fmt(number):
    """Redondea solo al imprimir y distingue una mediana ausente del cero."""
    return 'NA' if number is None else f'{float(number):+.6f}'


def matrix(n, prefix=''):
    """El primer digito describe el inicio y el segundo el final de la pareja."""
    a, b, c, d = (n[prefix+k] for k in reader.CLASSES)
    return f'{a} {b} {c} {d} aciertos {a+b} {a+c} saldo {c-b:+d}' if a+b+c+d else 'NA'


def temporal(label, pairs, planned):
    """Cada brazo conserva su propio subconjunto de parejas con calidad comparable."""
    for arm in ('a', 'b'):
        n, dt, dl = compare((getattr(x, arm), getattr(y, arm)) for x, y in pairs)
        discordant = n['igual_10'] + n['igual_01']
        print(label, arm.upper(), 'calendario', f"{n['pares']}/{planned}", matrix(n),
              'asignaciones inicial final ambas', n['inicial'], n['final'], n['ambas'])
        print(label, arm.upper(), 'igual geometria', n['iguales'], matrix(n, 'igual_'),
              'dT11 dL', fmt(dt), fmt(dl), 'discordantes', discordant,
              'favor T11 L', n['favor_T11'], n['favor_L'], 'empates T11 L', n['empate_T11'], n['empate_L'])


def contrast(label, rows):
    """Contrasta B menos A en la misma captura sin exigir pareja temporal disponible."""
    n = reader.tally(rows)
    changed = [p.value for p in rows if p.value is not None and p.value.changed]
    c, dt, dl = compare((x.a, x.b) for x in changed)
    print(label, 'calendario', f"{n['verificadas']}/{n['previstas']}", 'A B', n['A'], n['B'],
          'saldo', n['saldo'] if n['verificadas'] else 'NA', 'ambas', n['ambas'],
          'cambios', c['pares'], matrix(c), 'ambas', c['ambas'], 'igual geometria', c['iguales'],
          matrix(c, 'igual_'), 'dT11 dL', fmt(dt), fmt(dl))


@reader.host.scope()
def report(path):
    """Valida el control aparte o ambos bloques juntos sin dar votos a los vetos."""
    path = Path(path)
    if path.name == reader.CONTROL:
        names, blocks = (path.name,), (reader.read_series(path),)
        intact = not blocks[0][1]
        print('Control tecnico separado del contraste principal')
    else:
        names = reader.SERIES
        blocks, intact = reader.evaluate(path)
        print('Bloques principales sin controles')
    print('PH i e i +', GAP, 'final menos inicial. Matrices 11 10 01 00. Medianas de cambios por pareja.')
    all_pairs, comparisons = [], []
    total = sum(len(reader.OUTPUTS[name]) for name in names)
    for name, (data, invalid) in zip(names, blocks, strict=True):
        for i in range(len(data['order'])):
            label = f'{name} sesion {i+1}'
            reason = invalid.get(i)
            row = data['sessions'][i] if reason is None else None
            positions = reader.positions(name, i, row, reason)
            comparisons.extend((j, p) for j, p in enumerate(positions) if not p.identity)
            if reason is not None:
                print(label, 'sin verificar', reason)
                pairs = []
            else:
                pairs = match(positions, row)
            temporal(label, pairs, PLANNED)
            all_pairs.extend(pairs)
    temporal('Total', all_pairs, total*PLANNED)
    print('Deteccion inicial y final entre parejas verificadas')
    for key in reader.CLASSES:
        group = [(x, y) for x, y in all_pairs if f'{int(x.lock)}{int(y.lock)}' == key]
        temporal('lock '+key, group, len(group))
    print('Misma captura B menos A. Calidad solo en cambios con doble asignacion de igual geometria.')
    contrast('Total', [p for _, p in comparisons])
    for j in range(0, 2*GAP, QUARTER):
        start = reader.CALIBRATION+j
        contrast(f'PH{start}-{start+QUARTER-1}', [p for k, p in comparisons if j <= k < j+QUARTER])
    for phase in reader.PHASES:
        contrast(f'fase {phase}', [p for _, p in comparisons if p.phase == phase])
    print('Integridad COAST', 'PASS' if intact else 'FAIL', 'sin dictamen de continuidad')
    return intact


def self_test():
    """Utiliza unicamente datos sinteticos en memoria."""
    import unittest
    import coast_temporal_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(coast_temporal_test)
    require(suite.countTestCases() > 0, 'sin pruebas temporales')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('coast_temporal.py coastcheck.json | coast_b.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *reader.ERRORS) as exc:
        print('Temporal COAST FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
