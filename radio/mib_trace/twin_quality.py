# SPDX-License-Identifier: AGPL-3.0-or-later
"""Diagnostico local de pilotos y dispersion sobre las decisiones emparejadas TWIN."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from pathlib import Path
import sys

from confirmhold_metrics import result
from gain_quality import ARMS, FIELDS, MISSING, Crosses, average, compare, fmt, measure, quality, sign
from margin_host import require
from truth_metrics import ERRORS
import twin_host as host
import twin_metrics as reader
from twin_wire import Observation


EXCLUSIVE = '01_vs_10'
RATIO = 'Pfin/Pini'
TARGETS = (*ARMS, EXCLUSIVE)
JOINT = ('ambos', 'solo_L', 'solo_T11', 'ninguno', 'empate')


@dataclass(frozen=True)
class Reading:
    """Una sola medicion de calidad comun con las dos decisiones en su orden real."""
    i: int
    key: tuple
    values: dict
    bits: int
    observation: Observation


@dataclass(frozen=True)
class Session:
    """Separa las repeticiones de identidad y conserva hasta las posiciones sin iniciar."""
    name: str
    mode: int
    inv: int
    reason: str | None
    positions: tuple
    readings: tuple
    controls: tuple
    strata: dict


def analyze(name, i, row, reason=None):
    """Recibe el indice base cero y el veto de read_series o evaluate sin readmitir filas."""
    mode, inv = int(host.OUTPUTS[name][i]), int(host.INVERSIONS[name][i])
    positions = tuple(reader.positions(name, i, row, reason))
    require(len(positions) == host.SLOTS - host.CALIBRATION, 'posiciones TWIN incompletas')
    readings, controls = [], []
    if reason is None:
        require((row['mode'], row['inv']) == (mode, inv), 'modo o inversion TWIN incompatible')
        for ph, pos in enumerate(positions, host.CALIBRATION):
            # La etapa anterior al peso conserva exactamente las definiciones de GAIN.
            x = pos.value
            common = measure(row, ph, x, pos.order == 'WU')
            if common is None:
                continue
            require(common.key[0] == pos.phase and pos.identity == x.identity
                    and common.ok == (x.w if x.weighted else x.u),
                    f'orden o decision primaria incompatible en PH{ph}')
            item = Reading(ph, (*common.key, pos.order), common.values, common.bits, x)
            (controls if pos.identity else readings).append(item)
    totals = reader.tally(positions)
    require(totals['previstas'] == reader.COMPARISONS and totals['id_previstas'] == reader.IDENTITIES
            and totals['comparables'] == len(readings) and totals['id_identica'] == len(controls),
            'denominadores de calidad incompletos')
    strata = {} if name == host.CONTROL else {t: stratify(readings, t) for t in TARGETS}
    return Session(f'{Path(name).stem}/S{i+1}', mode, inv, reason, positions,
                   tuple(readings), tuple(controls), strata)


@dataclass(frozen=True)
class Stratum:
    """Cada grupo retiene los indices PH aunque no haya una segunda clase comparable."""
    key: tuple
    left: tuple
    right: tuple
    crosses: dict
    joint: Counter
    missing_r: tuple

    @property
    def size(self):
        """Los cruces de una misma lectura son dependientes."""
        return len(self.left) * len(self.right)


def pilot_dispersion(hit, miss):
    """Clasifica el acuerdo entre un T11 mas alto y una L menor en el acierto."""
    t = sign(hit.values['T11B'], miss.values['T11B'])
    lower = sign(miss.values['L'], hit.values['L'])
    if t == 0 or lower == 0:
        return 'empate'
    if t > 0:
        return 'ambos' if lower > 0 else 'solo_T11'
    return 'solo_L' if lower > 0 else 'ninguno'


def stratify(readings, target):
    """Forma los cruces dentro de un reinicio a igual geometria, piloto y orden."""
    require(target in TARGETS, 'contraste TWIN desconocido')
    groups = defaultdict(lambda: ([], []))
    for item in readings:
        x = item.observation
        require(x.outcome in reader.CLASSES, 'una identidad no aporta votos')
        left, right = groups[item.key]
        if target == EXCLUSIVE:
            if x.outcome not in ('01', '10'):
                continue
            first = x.outcome == '01'
        else:
            first = x.u if target == 'U' else x.w
        (left if first else right).append(item)
    strata = []
    for key, (left, right) in sorted(groups.items()):
        # 01 frente a 10 invierte todos los signos salvo la razon sin orientacion.
        counts = {}
        for field in FIELDS:
            a, b = (right, left) if target == EXCLUSIVE and field != RATIO else (left, right)
            counts[field] = compare(field, [r.values[field] for r in a], [r.values[field] for r in b])
        joint = Counter()
        if target in ARMS:
            joint.update(pilot_dispersion(a, b) for a, b in product(left, right))
        missing = tuple(r.i for r in left + right if r.values['R'] is None)
        strata.append(Stratum(key, tuple(r.i for r in left), tuple(r.i for r in right),
                              counts, joint, missing))
    return tuple(strata)


def score(strata, field):
    """Igual peso por estrato mixto. Una R ausente deja sin puntuacion R al reinicio."""
    if field == RATIO or (field == 'R' and any(s.missing_r for s in strata)):
        return None
    return average(s.crosses[field].score for s in strata)


def agreement(groups):
    """Calcula la fraccion favorable a L a partir de las dos proporciones ponderadas."""
    counts = Counter()
    shares = []
    for strata in groups:
        mixed = [s for s in strata if s.size]
        if mixed:
            for s in mixed:
                require(s.joint.total() == s.size, 'cruces de T11 y L incompletos')
                counts.update(s.joint)
            shares.append(tuple(average(Fraction(s.joint[k], s.size) for s in mixed)
                                for k in ('solo_L', 'solo_T11')))
    a, b = (sum((x[i] for x in shares), Fraction()) for i in range(2))
    fraction = a / (a+b) if a+b else None
    return counts, shares, fraction


def coverage(label, sessions, phase):
    """Muestra las oportunidades y las mediciones por clase sin mezclar las identidades."""
    positions = [p for session in sessions for p in session.positions
                 if phase is None or p.phase == phase]
    rows = [x for session in sessions for x in session.readings if phase is None or x.key[0] == phase]
    ids = [x for session in sessions for x in session.controls if phase is None or x.key[0] == phase]
    n = reader.tally(positions)
    require(n['comparables'] == len(rows) and n['id_identica'] == len(ids), 'lecturas fuera de fase')
    print('cobertura', label, 'reinicios', f'{sum(s.reason is None for s in sessions)}/{len(sessions)}',
          'comparables', f"{len(rows)}/{n['previstas']}", *(f'{k} {n[k]}' for k in reader.EXCLUSIONS),
          'identidades', f"{len(ids)}/{n['id_previstas']}",
          *(f"id_{k} {n['id_'+k]}" for k in reader.EXCLUSIONS))
    quality(label, 'comparaciones', rows)
    for state in reader.CLASSES:
        quality(label, state, [x for x in rows if x.observation.outcome == state])
    for arm in ARMS:
        attr = arm.lower()
        for accepted, status in ((True, 'acierto'), (False, 'fallo')):
            quality(label, f'{arm}_{status}',
                    [x for x in rows if getattr(x.observation, attr) is accepted])
        repeats = [x for x in ids if getattr(x.observation, attr) is not None]
        hits = sum(getattr(x.observation, attr) for x in repeats)
        print('identidad', label, arm, 'aciertos_fallos', hits, len(repeats)-hits)
        quality(label, f'identidad_{arm}', repeats)


def detail(session):
    """Conserva los indices PH en el orden original para reproducir cada estrato."""
    print('reinicio', session.name, 'modo', session.mode, 'inv', session.inv)
    if session.reason is not None:
        print('excluido', session.name, session.reason, 'calidad', MISSING)
    missing = defaultdict(list)
    for i, p in enumerate(session.positions, host.CALIBRATION):
        if p.value is None:
            missing[('id_' if p.identity else '') + p.status].append(i)
    for reason, indices in sorted(missing.items()):
        print('PH', session.name, reason, indices)
    for target, strata in session.strata.items():
        for s in strata:
            print('estrato', session.name, target, 'fase_RV_rb_nr_K_CFI_paridad_orden', *s.key,
                  'PH_izquierda', s.left, 'PH_derecha', s.right, 'PH_R_indefinida', s.missing_r,
                  'cruces', s.size, 'ternas', *(str(s.crosses[k]) for k in FIELDS))


def contrast(label, sessions, phase, target):
    """Distingue recuentos brutos de la media por estrato y luego por reinicio."""
    groups = [tuple(s for s in session.strata[target] if phase is None or s.key[0] == phase)
              for session in sessions]
    strata = [s for group in groups for s in group]
    mixed = [s for s in strata if s.size]
    total = sum(s.size for s in mixed)
    name = f'{label}/{target}'
    print('contraste', name, 'mixtos', f'{len(mixed)}/{len(strata)}',
          'izquierda_derecha_comparables', sum(len(s.left) for s in mixed), sum(len(s.right) for s in mixed),
          'sin_contraparte', sum(len(s.left) for s in strata if not s.size),
          sum(len(s.right) for s in strata if not s.size), 'cruces_dependientes', total,
          'R_indefinida', sum(len(s.missing_r) for s in strata))
    for k in FIELDS:
        counts = Crosses(*(sum(getattr(s.crosses[k], attr) for s in mixed)
                           for attr in ('wins', 'ties', 'losses')))
        if k == RATIO:
            print('razon', name, k, 'mayor_igual_menor', str(counts), 'sin orientacion')
            continue
        scores = [v for group in groups if (v := score(group, k)) is not None]
        mean = average(scores)
        print('indicador', name, k, 'cruces', f'{counts.total}/{total}', str(counts),
              'reinicios', f'{len(scores)}/{len(sessions)}', 'media_disponible', fmt(mean),
              'exacta', MISSING if mean is None else mean,
              'media_completa', fmt(mean) if len(scores) == len(sessions) else MISSING)
    if target in ARMS:
        counts, shares, fraction = agreement(groups)
        directions = Counter(sign(a, b) for a, b in shares)
        print('T11_L', name, 'cruces', counts.total(), *(f'{k} {counts[k]}' for k in JOINT),
              'fraccion_L_desacuerdos', fmt(fraction), 'exacta', MISSING if fraction is None else fraction,
              'reinicios', f'{len(shares)}/{len(sessions)}', 'L_empate_T11',
              *(directions[k] for k in (1, 0, -1)))


def summarize(label, sessions, technical, phase=None):
    """El control comparte solo las tablas descriptivas y nunca aporta un cruce."""
    if phase is not None:
        label += f'/F{phase}'
        sessions = [s for s in sessions if any(p.phase == phase for p in s.positions)]
    coverage(label, sessions, phase)
    if not technical:
        for target in TARGETS:
            contrast(label, sessions, phase, target)


def report(paths):
    """Reutiliza la admision conjunta. El codigo de salida solo refleja integridad."""
    paths = tuple(map(Path, paths))
    names = tuple(path.name for path in paths)
    technical = names == (host.CONTROL,)
    require(technical or (names == host.SERIES and paths[0].resolve() == paths[1].with_name(names[0]).resolve()),
            'se requiere el control solo o ambos bloques en orden y en la misma carpeta')
    if technical:
        blocks = (reader.read_series(paths[0]),)
        intact = not blocks[0][1]
    else:
        blocks, intact = reader.evaluate(paths[-1])
    print('TWIN control tecnico fuera del contraste' if technical else 'TWIN diagnostico descriptivo')
    print('Tras calibrar. Orden de medianas y ternas', *FIELDS)
    print('C T P11B D L en unidades de 0.0001. D antes del peso no es EVM. L pondera D0B y D1B por E.')
    print('Ceros y recortes sobre las mismas componentes antes de acumular. Cola por lectura.')
    print('Medianas de R solo sobre las definidas. Las identidades se describen aparte.')
    if not technical:
        print('Izquierda y derecha son acierto y fallo del metodo o bien 01 y 10 en ese orden.')
        print('Ternas favorable/empate/contrario. Acierto con T P11B C R mayores y D L menores.')
        print('01 con T P11B C R menores y D L mayores. Pfin/Pini solo mayor/igual/menor.')
        print('Cruces dependientes. Medio punto por empate, medias por estrato mixto y por reinicio.')
        print('Una R ausente entre las clases comparadas impide puntuar R en ese reinicio del grupo.')
        print('T11_L separa empates en cualquier indicador. Fraccion L a partir de medias de proporciones.')
    all_sessions = []
    for path, (data, invalid) in zip(paths, blocks, strict=True):
        order = host.OUTPUTS[path.name]
        require(data['order'] == order and set(invalid) <= set(range(len(order))),
                'orden o indices de exclusion incompatibles')
        print('archivo', path.name, 'imagen', data['sha256'])
        sessions = []
        for i in range(len(order)):
            row = data['sessions'][i] if i < len(data['sessions']) else None
            session = analyze(path.name, i, row, invalid.get(i))
            sessions.append(session)
            detail(session)
            summarize(session.name, [session], technical)
            for phase in sorted({p.phase for p in session.positions}):
                summarize(session.name, [session], technical, phase)
        summarize(path.stem, sessions, technical)
        all_sessions.extend(sessions)
    valid = sum(s.reason is None for s in all_sessions)
    intact = intact and valid == len(all_sessions)
    if technical:
        print('Control tecnico TWIN', result(intact), 'sin dictamen de asociacion')
    else:
        for phase in reader.PHASES:
            summarize('ambos', all_sessions, False, phase)
        summarize('ambos', all_sessions, False)
        print('Integridad para calidad TWIN', result(intact), f'{valid}/{len(all_sessions)}')
        print('Diagnostico secundario sin seleccion ni dictamen de continuidad.')
    return intact


def self_test():
    """Ejecuta las pruebas locales sin imagen, archivos de medicion ni dispositivo."""
    import unittest
    import twin_quality_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(twin_quality_test)
    require(suite.countTestCases() > 0, 'sin pruebas de calidad TWIN')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) not in (1, 2):
        sys.exit('twin_quality.py --self-test | twincheck.json | twin_a.json twin_b.json')
    try:
        ok = self_test() if args == ['--self-test'] else report(args)
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        reason = exc if isinstance(exc, ValueError) else 'Revisar los registros locales.'
        print('Diagnostico TWIN no verificable.', reason)
        sys.exit(2)
