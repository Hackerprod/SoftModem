# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita BALANCE sin elegir un receptor ni volver a abrir la seleccion SCRATCH."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from statistics import mean, median
import sys

import balance_host as host
from margin_host import require
from probe_host import CPU_MHZ, PHASES
from scratch_pairs import concordance, strata
from si_integrity import issues

RESETS = len(host.ORDER)
FIRST = range(host.CALIBRATION, host.SLOTS, 2)
PLANNED = len(FIRST) // 2
OBSERVER = ('format', 'schema', 'length', 'equals', 'non_ascii')
ZONES = ((0, 'T11/D11'), (2, 'T23/D1'), (4, 'T01/D0'))
OUTCOMES = ('both', 'pilot', 'data', 'neither', 'tie')


def unique_fields(items):
    """Evita que una segunda copia de una clave oculte un fallo."""
    fields = dict(items)
    require(len(fields) == len(items), 'campo JSON duplicado')
    return fields


def validate(row, index):
    """Reproduce Y1 y los vetos heredados sin ejecutar la seleccion de SPAN."""
    obs = row['observer']
    require(isinstance(obs, dict) and set(obs) == set(OBSERVER)
            and all(type(v) is int and v >= 0 for v in obs.values()), 'observador invalido')
    if any(obs.values()):
        print('rechazos del lector', index + 1, {k: obs[k] for k in OBSERVER})
    require(row['status'] == 'complete' and not any(obs.values()), 'registro incompleto o rechazado')
    stats = host.validate(row, index)
    errors = issues(row)
    require(not errors, 'SI ' + ', '.join(errors))
    require(not stats['pool_failures'] and not stats['bank_failures'], 'fallo POOL o BANK')
    require(stats['y1_packets'] == 2 * host.SLOTS and not stats['y1_damaged']
            and not stats['y1_missing'], 'rondas Y1 incompletas')
    ph = row['ph']
    require(len(ph) == row['si']['si_attempts'] == host.SLOTS
            and all(p['ok'] and p['work'] for p in ph), 'barrido incompleto')
    # El validador de RUSE comprueba tambien las dos CFI y el modo activo por subtrama.
    coverage = Counter({f"SF{r['sf']}": r['active'] for r in row['ruse']})
    require(coverage == Counter(SF5=host.SLOTS, SF6=host.SLOTS), 'cobertura RUSE incompleta')
    probes = row['probe']
    require(Counter((p['sf'], p['phase']) for p in probes)
            == Counter((sf, phase) for sf in (0, 5) for phase in PHASES), 'faltan sondeos')
    require(all(p['ok'] and not p['err'] and p['alt'] < 250000
                and (not p['strong'] or (p['same'] and p['half'])) for p in probes), 'veto PROBE')
    require(all(p['dt'] > 0 and p['step'] == 2 for p in ph[1:]), 'intervalo no nominal')
    labels = row['span']
    require(all(not row['join'][i]['used'] and labels[i]['b'] == labels[i+1]['b']
                for i in FIRST), 'primera combinada o brazo distinto')
    bands = Counter((labels[i]['b'], labels[i]['parity']) for i in FIRST)
    require(bands == Counter({(a, p): PLANNED // 2 for a in (0, 1) for p in (0, 1)}),
            'reparto de brazos o paridades incorrecto')
    coverage.update(Y1=stats['y1_packets'], PROBE=len(probes), dt=len(ph)-1)
    return coverage, [p['dt'] for p in ph[1:]]


def timing(ticks):
    """Compara ciclos enteros antes de pasar a ms para conservar excesos de un ciclo."""
    if not ticks:
        return 'sin intervalos'
    scale = CPU_MHZ * 1000
    times = ' '.join(f'{t/scale:.9f}' for t in (min(ticks), median(ticks), max(ticks)))
    over = sum(t > 40 * scale for t in ticks)
    return f'dt ms min mediana max {times} sobre 40 ms {over}/{len(ticks)}'


def balance(groups, arm, key):
    """Cada estrato mixto aporta una fraccion incluso si todos sus cruces empatan."""
    counts = Counter()
    scores = []
    for label, (miss, hit) in groups.items():
        if label[0] != arm or not miss or not hit:
            continue
        c = concordance({label: (miss, hit)}, key, arm)
        n = len(miss) * len(hit)
        require(c.total() == n, 'cruces sin clasificar')
        counts.update(c)
        scores.append(Fraction(c['data'] - c['pilot'], n))
    return counts, mean(scores) if scores else None


def readings(groups, arm):
    """Separa una ausencia observada de una primera lectura que no se pudo validar."""
    if groups is None:
        return Counter(planned=PLANNED, unknown=PLANNED)
    pairs = [v for k, v in groups.items() if k[0] == arm]
    hits = sum(len(hit) for miss, hit in pairs)
    misses = sum(len(miss) for miss, hit in pairs)
    return Counter(planned=PLANNED, hits=hits, misses=misses, absent=PLANNED-hits-misses,
                   strata=len(pairs), mixed=sum(all(v) for v in pairs))


def number(value):
    """Reserva N/D para la falta de comparaciones y conserva el cero observado."""
    return 'N/D' if value is None else f'{float(value):+.8f}'


def diagnosis(sessions):
    """Mantiene los brazos separados y el mismo peso para cada reinicio comparable."""
    print('Diagnostico descriptivo. Cruces dependientes. T11/D11 principal, otras zonas secundarias.')
    print('sesion brazo previstas aciertos fallos ausencias sin_validar estratos mixtos')
    fields = ('planned', 'hits', 'misses', 'absent', 'unknown', 'strata', 'mixed')
    for arm, name in enumerate(('A', 'B')):
        rows = [readings(g, arm) for g in sessions]
        for label, counts in zip([*range(1, RESETS+1), 'total'], [*rows, sum(rows, Counter())]):
            print(label, name, *(counts[k] for k in fields))
    print('sesion brazo zona cruces ambos solo_T solo_D ninguno empate balance')
    for key, zone in ZONES:
        for arm, name in enumerate(('A', 'B')):
            total, scores = Counter(), []
            for i, groups in enumerate(sessions, 1):
                c, value = balance(groups or {}, arm, key)
                print(i, name, zone, c.total(), *(c[k] for k in OUTCOMES), number(value))
                total.update(c)
                if value is not None:
                    scores.append(value)
            avg = mean(scores) if scores else None
            print('total', name, zone, total.total(), *(total[k] for k in OUTCOMES),
                  f'media {RESETS}/{RESETS}', number(avg if len(scores) == RESETS else None),
                  f'descriptiva {len(scores)}/{RESETS}', number(avg))


def audit(data):
    """Cuenta todos los reinicios previstos sin sustituir los ausentes o invalidos."""
    host.configure()
    require((data['order'], host.ORDER, host.INVERSE, host.SLOTS, host.CALIBRATION)
            == ('23232323', '23232323', '00111100', 96, 8), 'plan BALANCE incorrecto')
    image = Path(__file__).with_name('scratch.bin')
    require(hashlib.sha256(image.read_bytes()).hexdigest() == host.IMAGE_SHA256
            == data['sha256'].lower(), 'SHA256 de SCRATCH incorrecto')
    rows = data['sessions']
    require(isinstance(rows, list) and len(rows) <= RESETS, 'serie inesperada')
    sessions = [None] * RESETS
    total, ticks = Counter(), []
    for ix in range(RESETS):
        try:
            require(ix < len(rows), 'sin iniciar')
            coverage, times = validate(rows[ix], ix)
            sessions[ix] = strata(rows[ix])
        except (KeyError, TypeError, ValueError, IndexError, AttributeError, OverflowError) as exc:
            print('sesion', ix+1, 'FAIL', exc)
            continue
        total.update(coverage)
        ticks.extend(times)
        print('sesion', ix+1, 'validada', dict(coverage), timing(times))
    n = RESETS * host.SLOTS
    expected = Counter(SF5=n, SF6=n, Y1=2*n, PROBE=4*RESETS, dt=n-RESETS)
    valid = sum(g is not None for g in sessions)
    intact = valid == RESETS and total == expected
    print('cobertura validada', *(f'{k} {total[k]}/{v}' for k, v in expected.items()), timing(ticks))
    print('Integridad BALANCE', 'PASS' if intact else 'FAIL', f'{valid}/{RESETS}')
    diagnosis(sessions)
    return intact


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('balance_metrics.py balance.json')
    print('SCRATCH sigue en FAIL. Sin seleccion. HOLD no habilitado.')
    try:
        payload = json.loads(Path(sys.argv[1]).read_text(encoding='utf8'), object_pairs_hook=unique_fields)
        sys.exit(0 if audit(payload) else 2)
    except (OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
        print('Integridad BALANCE FAIL', exc)
        sys.exit(2)
