# SPDX-License-Identifier: AGPL-3.0-or-later
"""Diagnostico local de SOLO sobre indicadores ya verificados por el lector comun."""
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from statistics import median
import sys

import confirm_diagnostics as diag
import confirmhold_gaps as gaps
import confirmhold_metrics as hold
from margin_host import require
import solo_host as host
from solo_metrics import read_series
from truth_metrics import ERRORS, LIMIT, OUTCOMES, RV, ZONES


CLASSES = ('11', '10', '01', '00')
MODES = (2, 3)
MISSING = 'N/D'


@dataclass(frozen=True)
class Pair:
    """Las dos medidas son previas a la suma y el intervalo empieza en la segunda."""
    first: gaps.Reading
    second: gaps.Reading
    parity: int
    status: int
    cycles: int
    after: hold.Interval | None

    @property
    def kind(self):
        """Solo una suma con sombra permite saber si combinar ayudo o perjudico."""
        if self.second.route == 'suma':
            return 'suma'
        return 'control' if self.status else 'sin_sombra'

    @property
    def outcome(self):
        """El primer digito expresa la aceptacion primaria y el segundo la aislada."""
        require(self.kind == 'suma' and self.status, 'pareja sin comparacion')
        return f'{int(self.second.ok)}{int(bool(self.status & host.UPER))}'

    @property
    def change(self):
        """Conserva los seis cambios en escala original y sin redondeos."""
        a, b = self.first.sample.values, self.second.sample.values
        return tuple(y-x for x, y in zip(a[:6], b[:6], strict=True))


@dataclass(frozen=True)
class Session:
    """El contraste por estrato se calcula antes de reunir reinicios o bloques."""
    mode: int
    pairs: tuple
    contrasts: dict


def analyze(row):
    """Usa las decisiones primarias para las rachas y todas las primeras fiables para calidad."""
    readings = [gaps.observation(row, i) for i in range(host.CALIBRATION, host.SLOTS)]
    _, _, internal = hold.intervals(row['ph'])
    pairs = []
    for j, (status, cycles) in enumerate(host.pairs(row)):
        a, b = readings[2*j:2*j+2]
        # El dt de PH siguiente incluye el coste completo, tambien si excede el limite.
        link = internal[2*j+1] if b.slot+1 < host.SLOTS else None
        pairs.append(Pair(a, b, row['span'][b.slot]['parity'], status, cycles, link))
    require(len(pairs) == hold.PAIRS, 'diagnostico incompleto')
    groups = gaps.group(readings)
    contrasts = {route: diag.contrasts(groups, (route, True), (route, False)) for route in gaps.ROUTES}
    return Session(row['mode'], tuple(pairs), contrasts)


def medians(samples):
    """Separa el cociente agrupado de ceros de la mediana de las tasas individuales."""
    if not samples:
        return MISSING
    zero = sum(s.zero for s in samples)
    bits = sum(s.bits for s in samples)
    centers = [median(v) for v in zip(*(s.values for s in samples), strict=True)]
    return f'{zero}/{bits} ' + ' '.join(f'{float(v):.8f}'.rstrip('0').rstrip('.') for v in centers)


def domains(pairs):
    """Separa cualquier empate de los demas cambios mixtos en cada nivel del protocolo."""
    groups = {k: [] for k in ('total', 'D3', 'D3T3', 'D3_empate_T', 'D3_resto_T',
                              'fuera_D3', 'empate_D', 'resto_D')}
    for p in pairs:
        if p.kind != 'suma':
            continue
        groups['total'].append(p)
        delta = p.change
        t, d = delta[::2], delta[1::2]
        if all(x < 0 for x in d):
            groups['D3'].append(p)
            key = 'D3T3' if all(x > 0 for x in t) else 'D3_empate_T' if 0 in t else 'D3_resto_T'
        else:
            groups['fuera_D3'].append(p)
            key = 'empate_D' if 0 in d else 'resto_D'
        groups[key].append(p)
    return groups


def counts(group):
    """El saldo mantiene el denominador de todas las sumas comparables de su grupo."""
    c = Counter(p.outcome for p in group)
    balance = f"{c['01']-c['10']}/{len(group)}" if group else MISSING
    return tuple(c[k] for k in CLASSES), balance


def show_classes(name, pairs):
    """Desglosa perjuicios dentro y fuera del criterio y las dos lecturas de cada clase."""
    groups = domains(pairs)
    for key, group in groups.items():
        numbers, balance = counts(group)
        print('comparacion', name, key, len(group), *numbers, 'saldo', balance,
              'empates_D_T', sum(0 in p.change[1::2] for p in group),
              sum(0 in p.change[::2] for p in group))
    for outcome in CLASSES:
        rows = [p for p in groups['total'] if p.outcome == outcome]
        print('calidad_sumas', name, outcome, len(rows), 'primera', medians([p.first.sample for p in rows]),
              'segunda', medians([p.second.sample for p in rows]))
    return counts(groups['D3'])[0]


def show_routes(name, sessions, pairs, expected):
    """Los cruces son dependientes y los promedios dan el mismo peso a cada sesion comparable."""
    for route in gaps.ROUTES:
        batch = [r for p in pairs for r in (p.first, p.second) if r.route == route and r.sample]
        valid = [r.sample for r in batch if r.ok]
        failed = [r.sample for r in batch if not r.ok]
        print('ruta', name, route, 'fiables', len(batch), 'aciertos', len(valid), medians(valid),
              'fallos', len(failed), medians(failed))
        comparisons = [s.contrasts[route] for s in sessions]
        c = sum((stats for stats, _ in comparisons), Counter())
        scores = [v for _, v in comparisons if v]
        require(c['X'] + c['sin_X'] == len(valid) and c['Y'] + c['sin_Y'] == len(failed),
                'desglose de lecturas incompatibles')
        print('contraste', name, route, 'sesiones', f'{len(scores)}/{expected}',
              'mixtos/estratos', f"{c['mixtos']}/{c['estratos']}" if c['estratos'] else MISSING,
              'X_Y_sinX_sinY_cruces', c['X'], c['Y'], c['sin_X'], c['sin_Y'], c['cruces'],
              'media_disponible', diag.values(diag.averages(scores)))
        for _, zone in ZONES:
            hits = [c[zone, k] for k in OUTCOMES]
            require(sum(hits) == c['cruces'], 'cruces incompletos')
            print('zona', name, route, zone, *hits, 'empates_T_D', c[zone, 'empate_T'], c[zone, 'empate_D'],
                  'solo_D_con_mas_Z_G', c[zone, 'solo_D_Z'], c[zone, 'solo_D_G'])


def show_cost(name, pairs):
    """Compara intervalos con el mismo origen de pareja sin imputar un sucesor a PH103."""
    for kind in ('suma', 'control', 'sin_sombra'):
        rows = [p for p in pairs if p.kind == kind]
        times = [p.after for p in rows if p.after]
        dt = [t.dt for t in times]
        cost = [p.cycles for p in rows if p.status]
        print('coste', name, kind, 'n', len(rows), 'ciclos_min_med_max',
              (min(cost), median(cost), max(cost)) if cost else MISSING,
              'sin_sucesor', len(rows)-len(times), 'posteriores_en_plazo',
              f'{sum(t.valid for t in times)}/{len(times)}' if times else MISSING,
              'dt_min_med_max', (min(dt), median(dt), max(dt)) if dt else MISSING)


def summarize(name, sessions, expected, technical=False):
    """Excluye reinicios no verificables sin convertirlos en ausencias o fallos de CRC."""
    pairs = [p for s in sessions for p in s.pairs]
    print('grupo', name, 'reinicios', f'{len(sessions)}/{expected}', 'parejas_previstas', expected*hold.PAIRS,
          'sin_verificar', (expected-len(sessions))*hold.PAIRS,
          'parejas_con_acierto', sum(p.first.ok or p.second.ok for p in pairs))
    for label, readings in (('primera', [p.first for p in pairs]), ('segunda', [p.second for p in pairs])):
        c = Counter(r.state for r in readings)
        require(sum(c[k] for k in gaps.STATES) == len(pairs), 'lecturas sin clasificar')
        print('primaria', name, label, *gaps.STATES, *(c[k] for k in gaps.STATES))
    # Los turnos reservados para repetir se pierden por suma prioritaria o por ausencia.
    for parity in (0, 1):
        slots = [s.pairs[j] for s in sessions for j in host.CONTROL_SLOTS if s.pairs[j].parity == parity]
        used = Counter(p.kind for p in slots)
        expected_slots = expected*len(host.CONTROL_SLOTS)//2
        print('controles', name, 'paridad', parity, 'turnos_verificados', f'{len(slots)}/{expected_slots}',
              'identicos', used['control'], 'prioridad_suma', used['suma'], 'ausencia', used['sin_sombra'])
    show_cost(name, pairs)
    if not technical:
        show_routes(name, sessions, pairs, expected)
        return show_classes(name, pairs)


def detail(name, session, row, technical):
    """Expone cada sombra con su sucesor y cada racha con sus dos bordes cuando existen."""
    readings = [r for p in session.pairs for r in (p.first, p.second)]
    startup, transition, internal = hold.intervals(row['ph'])
    print('intervalos', name, 'calibracion_pasos_dt', [(t.step, t.dt) for t in startup],
          'entrada', [(t.step, t.dt) for t in transition],
          'B_en_plazo', f'{sum(t.valid for t in internal)}/{len(internal)}')
    diag.interval_detail(row, row['index']-1, True)
    windows = hold.continuity([int(r.ok) for r in readings])
    print('ventanas', name, 'fijas', windows.fixed, 'moviles', windows.moving,
          'racha_maxima', windows.longest)
    gaps.show_gaps(readings)
    for j, p in enumerate(session.pairs):
        if not p.status and p.after:
            continue
        suffix = [p.after.step, p.after.dt, p.after.dt-LIMIT] if p.after else ['sin_sucesor']
        print('sombra', name, 'j', j, 'PH', p.second.slot, p.kind, 'estado', p.status,
              'ciclos', p.cycles, 'posterior_pasos_dt_exceso', *suffix)
        if p.kind == 'suma' and not technical:
            print('suma', name, 'PH', p.first.slot, p.second.slot, 'clase', p.outcome,
                  'primera', medians([p.first.sample]), 'segunda', medians([p.second.sample]))


def repetition(cells, complete):
    """Un perjuicio repetido exige presencia en cada bloque y modo del diseno completo."""
    expected = {(block, mode) for block in host.SERIES for mode in MODES}
    present = {key for key, values in cells.items() if values[2]}
    comparable = {key for key, values in cells.items() if sum(values)}
    print('D3 combinaciones con 01', f'{len(present)}/{len(expected)}',
          'comparables', f'{len(comparable)}/{len(expected)}')
    if set(cells) != expected or not complete:
        return 'N/D por evidencia incompleta'
    if present == expected:
        return 'repetido'
    if present:
        return 'puntual sin repeticion completa'
    return 'sin observar' if comparable else 'N/D sin comparables'


def report(paths):
    """Un archivo aislado es descriptivo y el control tecnico nunca entra en el contraste."""
    paths = tuple(Path(path) for path in paths)
    names = tuple(path.name for path in paths)
    require((len(paths) == 1 and names[0] in (host.CONTROL, *host.SERIES))
            or (names == host.SERIES and len({p.resolve().parent for p in paths}) == 1),
            'serie no prevista')
    technical = names == (host.CONTROL,)
    print('Control tecnico separado del contraste' if technical else 'Serie principal de SOLO')
    print('PH desde cero. Ausente indica falta de asignacion fiable. Rachas de decisiones primarias.')
    print('Medianas por lectura. Ceros/E agrupados y', *diag.FIELDS, 'T y D en escala 10000.')
    print('Z es la fraccion de ceros por lectura. G es el giro absoluto en mrad.')
    print('Clases suma y segunda sola', *CLASSES, 'Saldo de perjuicios menos ayudas sobre comparables.')
    print('D3 baja las tres D. D3T3 exige ademas que suban las tres T. Empate si alguna se iguala.')
    print('Contrastes X acierto Y fallo. Medias Y menos X por estrato y luego sesion. Balances por zona.')
    print('Cruces dependientes por zona en orden ambos solo_T solo_D ninguno empate.')
    sessions, cells, expected = [], {}, Counter()
    complete = True
    for path in paths:
        data, invalid = read_series(path)
        order = list(map(int, data['order']))
        expected.update(order)
        print('archivo', path.name, 'orden', data['order'], 'imagen', data['sha256'])
        group = []
        for i, mode in enumerate(order):
            name = f'{path.stem}/S{i+1}'
            phase = 2*(mode-2)
            print('sesion', name, 'modo', mode, 'fases_RV', f'{phase}/{RV[phase]}', f'{phase+4}/{RV[phase+4]}')
            if i in invalid:
                complete = False
                print('excluida', name, invalid[i], 'sin verificar', hold.PAIRS, 'parejas. Rachas y calidad N/D')
                continue
            row = data['sessions'][i]
            session = analyze(row)
            detail(name, session, row, technical)
            summarize(name, [session], 1, technical)
            group.append(session)
        for mode in MODES:
            subset = [s for s in group if s.mode == mode]
            cells[path.name, mode] = summarize(f'{path.stem}/M{mode}', subset, order.count(mode), technical)
        summarize(path.stem, group, len(order), technical)
        sessions.extend(group)
    if len(paths) > 1:
        for mode in MODES:
            summarize(f'ambos/M{mode}', [s for s in sessions if s.mode == mode], expected[mode])
        summarize('ambos', sessions, expected.total())
        print('Perjuicio principal D3', repetition(cells, complete))
    else:
        print('Diagnostico aislado sin dictamen de repeticion')
    print('Integridad para diagnostico', hold.result(complete), 'sin inferir equivalencia ni causa fisica')
    return complete


def self_test():
    """Verifica el diagnostico en memoria con las dos copias sinteticas del lector."""
    from contextlib import redirect_stdout
    from dataclasses import replace
    from io import StringIO
    from itertools import product
    import json
    from unittest.mock import patch
    from solo_reader_test import BINARY, DIGEST, synthetic

    grants = set(range(host.SLOTS)) - {8, 20, 21}
    accepted = grants - {9, 10, 14, 16, 17, 18, 19, 102, 103}
    row = synthetic(0, grants=grants, accepted=accepted, times={12: LIMIT+1}, offsets={12: 0},
                    outcomes={1: True, 3: False, 4: True, 5: False, 47: True})
    host.validate(row, 0)
    s = analyze(row)
    groups = domains(s.pairs)
    require(counts(groups['total']) == ((1, 1, 2, 1), '1/5') and len(groups['empate_D']) == 5
            and counts(groups['D3']) == ((0,)*4, MISSING), 'clases, empates o saldo incorrectos')
    require(s.pairs[0].kind == 'control' and s.pairs[0].first.sample is None
            and s.pairs[1].after.dt == LIMIT+1 and not s.pairs[1].after.valid
            and s.pairs[-1].after is None, 'controles o sucesores incorrectos')
    readings = [r for p in s.pairs for r in (p.first, p.second)]
    runs = [(run[0].slot, run[-1].slot) for _, run, _ in gaps.gaps(readings)]
    require(runs == [(8, 10), (14, 14), (16, 21), (102, 103)]
            and s.contrasts['primera'][0]['Y'] == 5, 'rachas o primeras fiables incompletas')

    # Variar cada signo de cambio sin tocar el registro de prueba ni su transporte.
    p = s.pairs[4]
    for delta in product((-1, 0, 1), repeat=6):
        a = p.first.sample.values
        b = replace(p.second.sample, values=tuple(a[i]+v for i, v in enumerate(delta)) + a[6:])
        item = replace(p, second=replace(p.second, sample=b))
        group = domains([item, s.pairs[0]])
        t, d = delta[::2], delta[1::2]
        primary = d == (-1,)*3
        require(group['total'] == [item] and bool(group['D3']) == primary
                and bool(group['D3T3']) == (primary and t == (1,)*3)
                and bool(group['empate_D']) == (0 in d)
                and bool(group['D3_empate_T']) == (primary and 0 in t)
                and group['D3'] + group['fuera_D3'] == [item]
                and group['D3T3'] + group['D3_empate_T'] + group['D3_resto_T'] == group['D3']
                and group['empate_D'] + group['resto_D'] == group['fuera_D3'],
                'particion no estricta o control contado como suma')

    cells = dict.fromkeys(product(host.SERIES, MODES), (0, 0, 1, 0))
    with redirect_stdout(StringIO()):
        require(repetition(cells, True) == 'repetido' and repetition(cells, False).startswith(MISSING),
                'aceptacion con evidencia incompleta')
        cells[host.SERIES[-1], MODES[-1]] = (0, 1, 0, 0)
        require(repetition(cells, True).startswith('puntual'), 'tres combinaciones no prueban repeticion')
    # Simular solo los archivos. El lector conserva los controles de imagen, filas y barridos.
    data = {}
    for k, (name, order) in enumerate(host.OUTPUTS.items(), 1):
        rows = [synthetic(i, salt=k*len(host.ORDER)) for i in range(len(order))]
        data[name] = dict(order=order, sessions=rows, sha256=DIGEST)
    a, b = host.SERIES
    data[a]['sessions'][0] = row
    with patch.object(Path, 'read_text', lambda path, **kw: json.dumps(data[path.name])), \
            patch.object(Path, 'read_bytes', return_value=BINARY):
        with redirect_stdout(StringIO()) as output:
            require(report([host.CONTROL]) and 'comparacion ' not in output.getvalue(),
                    'control tecnico mezclado con el contraste')
        with redirect_stdout(StringIO()) as output:
            require(report(host.SERIES), 'bloques completos rechazados')
            require(all(t in output.getvalue() for t in ('sin_sucesor', 'antes N/D', 'despues N/D',
                                                         '94/95', 'N/D sin comparables')), 'diagnostico incompleto')
        data[b]['sessions'][0] = row
        with redirect_stdout(StringIO()) as output:
            require(not report(host.SERIES) and 'barrido Y1 ya utilizado' in output.getvalue()
                    and 'N/D por evidencia incompleta' in output.getvalue(), 'se acepto un barrido duplicado')
        data[b]['sessions'].pop()
        with redirect_stdout(StringIO()) as output:
            require(not report([b]) and 'sin iniciar sin verificar 48' in output.getvalue()
                    and 'sin dictamen de repeticion' in output.getvalue(), 'reinicio ausente aceptado')
    print('SOLO calidad PASS en memoria. 729 patrones de cambios y cuatro clases de resultado.')
    return True


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) not in (1, 2):
        sys.exit('solo_quality.py --self-test | solocheck.json | solo_a.json | solo_b.json | solo_a.json solo_b.json')
    if args == ['--self-test']:
        sys.exit(0 if self_test() else 2)
    try:
        sys.exit(0 if report(args) else 2)
    except (OSError, *ERRORS):
        sys.exit('Serie no verificable. Revisar orden, imagen y registros locales.')
