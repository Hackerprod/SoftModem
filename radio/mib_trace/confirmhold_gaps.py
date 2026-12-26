# SPDX-License-Identifier: AGPL-3.0-or-later
"""Diagnostica las perdidas de CONFIRMHOLD offline sin decidir la seleccion."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import sys

import confirm_diagnostics as diag
import confirmhold_host as host
import confirmhold_metrics as metrics
from confirmhold_host import CALIBRATION, ORDER, SLOTS
from confirmhold_metrics import WIDTH
from margin_host import require
from truth_metrics import ERRORS, LIMIT, OUTCOMES, RV, ZONES

ROUTES = ('primera', 'sola', 'suma')
STATES = ('aceptada', 'CRC', 'final', 'ausente')


@dataclass(frozen=True)
class Reading:
    """El indice es el PH original. La calibracion no pertenece a ninguna racha."""
    slot: int
    route: str
    state: str
    sample: diag.Sample | None

    @property
    def ok(self):
        """Solo la aceptacion estricta termina una racha de perdidas."""
        return self.state == 'aceptada'


def observation(row, i):
    """Conserva la medida B previa a la suma aunque tambien falle la otra lectura."""
    p, j = row['ph'][i], row['join'][i]
    second = (i - CALIBRATION) % 2
    require(row['span'][i]['b'] == 1 and (second or not j['used']), 'ruta inesperada')
    if not j['trust']:
        require(not (j['used'] or j['accepted'] or p['crc']), 'resultado sin asignacion')
        return Reading(i, 'segunda' if second else 'primera', 'ausente', None)
    route = ('suma' if j['used'] else 'sola') if second else 'primera'
    state = 'aceptada' if j['accepted'] else 'final' if p['crc'] else 'CRC'
    # sample usa span_metrics.match y conserva la etiqueta completa de BALANCE.
    return Reading(i, route, state, diag.sample(row, i))


def gaps(readings):
    """Cada tramo no vacio entre aciertos consecutivos incluye sus dos bordes si existen."""
    left = None
    start = 0
    for i, current in enumerate(readings):
        if current.ok:
            if i > start:
                yield left, readings[start:i], current
            left, start = current, i + 1
    if start < len(readings):
        yield left, readings[start:], None


def coverage(readings):
    """Cuenta por separado parejas, bloques fijos y ventanas moviles superpuestas."""
    hits = [int(r.ok) for r in readings]
    windows = metrics.continuity(hits)
    pairs = sum(any(hits[i:i+2]) for i in range(0, len(hits), 2))
    return pairs, windows.fixed, windows.moving


def group(readings):
    """Separa segundas solas y combinadas. Una ausencia no tiene calidad ni ruta de suma."""
    groups = defaultdict(list)
    for r in readings:
        if r.sample is not None:
            groups[r.route, r.ok].append(r.sample)
    return groups


def show_reading(label, r):
    """Imprime las referencias disponibles y marca expresamente los extremos abiertos."""
    if r is None:
        print(label, 'N/D')
        return
    sample = r.sample
    print(label, r.slot, r.route, r.state,
          'fase/RV', '%d/%d' % sample.label[2:4] if sample else 'N/D',
          'T/D', *(sample.values[:6] if sample else ('N/D',)),
          'ceros/E', f'{sample.zero}/{sample.bits}' if sample else 'N/D',
          'giro', sample.values[-1] if sample else 'N/D')


def show_gaps(readings):
    """Expone todas las rachas maximales, no solo las de longitud maxima."""
    runs = list(gaps(readings))
    lost = sum(len(run) for _, run, _ in runs)
    require(lost == sum(not r.ok for r in readings), 'faltan perdidas')
    print('rachas', len(runs), 'perdidas', f'{lost}/{len(readings)}',
          'longitud_maxima', max((len(run) for _, run, _ in runs), default=0))
    for k, (left, run, right) in enumerate(runs, 1):
        c = Counter(r.state for r in run)
        print('racha', k, 'PH', run[0].slot, run[-1].slot, 'longitud', len(run),
              'ausente CRC final', c['ausente'], c['CRC'], c['final'])
        show_reading('antes', left)
        for r in run:
            show_reading('perdida', r)
        show_reading('despues', right)


def show_times(row):
    """Distingue los enlaces iniciales, la transicion y los internos sin corregir dt."""
    names = ('calibracion', 'entrada', 'B')
    for name, links in zip(names, metrics.intervals(row['ph']), strict=True):
        within = sum(link.valid for link in links)
        print('intervalos', name, 'dos_pasos_hasta_40ms', f'{within}/{len(links)}',
              'dt_ciclos_min_max', min(link.dt for link in links), max(link.dt for link in links))
    # Para cada anomalia se informa tambien dt mas la variacion del anticipo.
    diag.interval_detail(row, row['index']-1, True)


def show_quality(row, readings):
    """Informa denominadores, ceros y giro por desenlace y el contraste interno de cada ruta."""
    groups = group(readings)
    for second in (False, True):
        part = readings[int(second)::2]
        phase = 2 * (row['mode'] - 2) + 4 * second
        counts = Counter(r.state for r in part)
        print('segundas' if second else 'primeras', 'fase/RV_prevista', f'{phase}/{RV[phase]}',
              'previstas', len(part), *STATES, *(counts[s] for s in STATES))
    results = {}
    for route in ROUTES:
        batch = [r for r in readings if r.route == route and r.sample is not None]
        print('ruta', route, 'fiables', len(batch), 'CRC', sum(r.state == 'CRC' for r in batch),
              'final', sum(r.state == 'final' for r in batch))
        for ok in (True, False):
            samples = groups[route, ok]
            zeros, bits = sum(r.zero for r in samples), sum(r.bits for r in samples)
            print('aceptadas' if ok else 'fallidas', f'{len(samples)}/{len(batch)}' if batch else 'N/D',
                  'ceros/E', f'{zeros}/{bits}' if bits else 'N/D',
                  'medias', diag.values(diag.averages([r.values for r in samples])))
        c, score = diag.contrasts(groups, (route, True), (route, False))
        require(c['X'] + c['sin_X'] + c['Y'] + c['sin_Y'] == len(batch),
                'lecturas sin contabilizar')
        print('estratos_mixtos', f"{c['mixtos']}/{c['estratos']}" if batch else 'N/D',
              'comparables_X_Y', c['X'], c['Y'],
              'sin_contraparte_X_Y', c['sin_X'], c['sin_Y'], 'cruces', c['cruces'],
              'Z_mayor empate_Z', c['Z_mayor'], c['empate_Z'], 'G_mayor empate_G', c['G_mayor'], c['empate_G'])
        for _, zone in ZONES:
            outcomes = [c[zone, key] for key in OUTCOMES]
            require(sum(outcomes) == c['cruces'], 'cruces sin clasificar')
            print(zone, 'ambos solo_T solo_D ninguno empate', *outcomes,
                  'empates_T_D', c[zone, 'empate_T'], c[zone, 'empate_D'])
        print('diferencias_y_balances', diag.values(score))
        results[route] = score
    return results


def describe(row):
    """Mantiene los tiempos y la continuidad independientes de las medidas de calidad."""
    readings = [observation(row, i) for i in range(CALIBRATION, SLOTS)]
    pairs, fixed, moving = coverage(readings)
    show_times(row)
    print('aceptadas', f'{sum(r.ok for r in readings)}/{len(readings)}',
          'parejas', f'{pairs}/{len(readings)//2}', 'bloques', f'{sum(map(bool, fixed))}/{len(fixed)}',
          fixed, 'moviles', f'{sum(map(bool, moving))}/{len(moving)}')
    show_gaps(readings)
    return show_quality(row, readings)


def audit(rows, repeated):
    """Distingue la integridad individual de los resultados de cadencia o calidad."""
    require(isinstance(rows, list) and len(rows) <= len(ORDER), 'serie incorrecta')
    valid, scores = 0, defaultdict(list)
    print('CONFIRMHOLD descriptivo. PH desde cero. Ausente indica falta de asignacion fiable.')
    print('T/D en escala 10000. Z = ceros SMT / E. G = giro absoluto en mrad. Medias por lectura.')
    print('Columnas', *diag.FIELDS, 'balances', *(zone for _, zone in ZONES))
    print('X aceptadas, Y fallidas. Diferencias Y menos X. Cruces dependientes. Peso igual por estrato mixto.')
    print('Balance = (solo_D menos solo_T) / cruces incluido empate. Primera principal. Segundas descriptivas.')
    for index in range(len(ORDER)):
        print('sesion', index+1)
        if index >= len(rows):
            print('sin iniciar. Rachas y contrastes N/D')
            continue
        if index in repeated:
            print('barrido Y1 repetido. Rachas y contrastes N/D')
            continue
        row = rows[index]
        try:
            try:
                host.validate(row, index)
                veto = False
            except ValueError as exc:
                # El rechazo posterior al CRC se describe solo si pasa el resto de los controles.
                if str(exc) != host.FINAL:
                    raise
                host.diagnostic(row, index)
                require(any(p['crc'] and not j['accepted'] for p, j in zip(row['ph'], row['join'], strict=True)),
                        'veto no identificado')
                veto = True
            print('transporte integro', 'con veto de validacion final' if veto else 'sin veto')
            result = describe(row)
        except ERRORS:
            print('registro no verificable. Rachas y contrastes N/D')
            continue
        valid += not veto
        for route, score in result.items():
            if score:
                scores[route].append(score)
    for route in ROUTES:
        values = scores[route]
        print('sesiones comparables', route, f'{len(values)}/{len(ORDER)}',
              'media_disponibles', diag.values(diag.averages(values)),
              'media_completa', diag.values(diag.averages(values)) if len(values) == len(ORDER) else 'N/D')
    print('registros integros sin veto', f'{valid}/{len(ORDER)}', 'sin decision de continuidad')
    return valid == len(ORDER)


def report(path):
    """Verifica la imagen y los tres conjuntos disjuntos antes de leer las oportunidades."""
    data, repeated = metrics.read_series(path)
    return audit(data['sessions'], repeated)


def self_test():
    """Ejercita bordes, rutas, ponderacion y tiempos en memoria sin abrir un dispositivo."""
    from contextlib import redirect_stdout
    from copy import deepcopy
    from io import StringIO
    from itertools import product
    from confirmhold_reader_test import synthetic

    # El oraculo delimita huecos por indices de aciertos, incluidos los dos centinelas.
    for bits in product((0, 1), repeat=WIDTH):
        records = [Reading(i, 'primera', 'aceptada' if bit else 'CRC', None)
                   for i, bit in enumerate(bits)]
        hits = [-1, *(i for i, bit in enumerate(bits) if bit), len(bits)]
        expected = [(a, list(range(a+1, b)), b) for a, b in zip(hits, hits[1:]) if b-a > 1]
        actual = [(l.slot if l else -1, [r.slot for r in run], h.slot if h else len(bits))
                  for l, run, h in gaps(records)]
        require(actual == expected, 'bordes de racha')

    # Se usan las dos rondas completas del lector incluso para el veto posterior al CRC.
    row = synthetic(0, grants=range(9, 19), accepted={13, 14, 15, 18}, used={11, 13},
                    final={16}, times={9: LIMIT+1}, offsets={9: 0})
    cases = ('ausente', 'CRC', 'CRC', 'CRC', 'CRC', 'aceptada',
             'aceptada', 'aceptada', 'final', 'CRC', 'aceptada', 'ausente')
    readings = [observation(row, i) for i in range(CALIBRATION, SLOTS)]
    require(tuple(r.state for r in readings[:len(cases)]) == cases, 'clasificacion')
    # La copia modificada prueba solo la extraccion. El transporte debe rechazarla.
    changed = deepcopy(row)
    changed['smt'][9]['zero'] = 4
    changed['qual'][9]['angle'] = -17
    require(readings[0].sample is None and observation(changed, 9).sample.values
            == (555, 556, 454, 152, 353, 51, Fraction(1, 128), 17), 'calidad B y ceros')
    first = group(readings)
    require([(len(first[r, True]), len(first[r, False])) for r in ROUTES] == [(2, 3), (1, 2), (1, 1)],
            'todas las fallidas fiables y segundas separadas')
    pairs, fixed, moving = coverage(readings)
    require(pairs == 3 and fixed == (3, 1) + (0,)*10 and len(moving) == 89, 'ventanas y parejas')
    series = [synthetic(i) for i in range(len(ORDER))]
    series[0] = synthetic(0, accepted=set(), times={9: LIMIT+1}, offsets={9: 0})
    with redirect_stdout(StringIO()) as output:
        scores = describe(row)
        require(audit(series, set()), 'tiempo y continuidad independientes del transporte')
        require(not audit([row, *series[1:]], set()), 'veto de validacion final')
        require(not audit([changed, *series[1:]], {2}), 'registro malformado o repetido')
    text = output.getvalue()
    require(all(score == (0,)*11 for score in scores.values()) and '94/95' in output.getvalue()
            and all(tag in text for tag in ('malla 9600000', 'longitud_maxima 96', 'antes N/D',
                                            'despues N/D', 'veto de validacion final', 'registro no verificable',
                                            'barrido Y1 repetido', 'registros integros sin veto 2/4')),
            'empates, exceso de un ciclo y rechazos')

    def point(label, t, d):
        """Conserva las seis coordenadas, los ceros y el giro en cada estrato de prueba."""
        return diag.Sample(label, (t, d)*3 + (0, 0), 0, 160)

    # El peso del estrato con dos cruces y un empate iguala al de un solo cruce.
    label = readings[2].sample.label
    other = (*label[:-1], 1)
    accepted = [point(label, 5, 5), point(other, 4, 4)]
    failed = [point(label, 6, 6), point(label, 5, 7), point(other, 3, 3)]
    for i in range(len(label)):
        different = list(label)
        different[i] += 10
        failed.append(point(tuple(different), 0, 0))
    c, score = diag.contrasts({'X': accepted, 'Y': failed}, 'X', 'Y')
    require(c['cruces'] == 3 and c['sin_Y'] == len(label) and c['mixtos'] == 2
            and score[-3:] == (Fraction(-1, 4),)*3
            and not diag.contrasts({'X': accepted}, 'X', 'Y')[1], 'ponderacion y ausencias')
    print('CONFIRMHOLD diagnostico en memoria PASS')
    return True


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('confirmhold_gaps.py confirmhold.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(Path(sys.argv[1]))
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS):
        sys.exit('Serie no verificable. Revisar la imagen y los registros locales.')
