# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contraste de dispersion GAIN sobre los reinicios admitidos por el lector comun."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from pathlib import Path
from statistics import median
import sys

from confirmhold_metrics import CALIBRATION, PAIRS, SLOTS, result
import gain_wire as wire
from margin_host import require
from truth_metrics import ERRORS, RV


ARMS = ('U', 'W')
PER_ARM = PAIRS // len(ARMS)
MODES = (2, 3)
ORDER = MODES * 2
D = ('D0B', 'D1B', 'D11B', 'L')
FIELDS = ('R', 'C', 'Pfin/Pini', 'T01B', 'T23B', 'T11B', 'P11B', *D)
MISSING = 'N/D'
HALF = Fraction(1, 2)


def fmt(value):
    """El redondeo solo se usa al imprimir el resumen descriptivo."""
    return MISSING if value is None else f'{float(value):.9g}'


def center(values):
    """La mediana de dos valores registrados se conserva como fraccion exacta."""
    data = [Fraction(x) for x in values if x is not None]
    return median(data) if data else None


def average(values):
    """Cada unidad comparable del nivel solicitado pesa lo mismo."""
    values = [x for x in values if x is not None]
    return sum(values, Fraction()) / len(values) if values else None


@dataclass(frozen=True)
class Reading:
    """La decision estricta puede usar suma. Las magnitudes son de una sola lectura."""
    ok: bool
    key: tuple
    values: dict
    bits: int
    observation: wire.Observation


@dataclass(frozen=True)
class Pair:
    """Las oportunidades sin asignacion conservan su turno sin aportar pilotos."""
    j: int
    parity: int
    first: Reading | None
    second: Reading | None
    used: bool

    @property
    def direct(self):
        """Una recuperacion nunca se atribuye a la primera lectura."""
        return self.first is not None and self.first.ok

    @property
    def ok(self):
        """Se cuenta la pareja una sola vez aun con dos aceptaciones."""
        return self.direct or (self.second is not None and self.second.ok)


def measure(row, i, observation, weighted):
    """Empareja los campos de G1 con el estimador temporal B de la misma Y1."""
    p, j, q, m, s = (row[k][i] for k in ('ph', 'join', 'qual', 'smt', 'span'))
    require(s['b'] == 1 and j['trust'] == p['grant'] == (observation is not None),
            f'asignacion G1 o estimador incompatible en PH{i}')
    if observation is None:
        require(not j['accepted'] and not j['used'], f'decision sin asignacion en PH{i}')
        return None
    g = observation
    bits = q['n0'] + q['n1']
    require(g.weighted == weighted and m['zero'] == (g.zero_w if weighted else g.zero_u)
            and bits > 0 and g.initial > 0 and g.final > 0, f'brazo o escala incompatible en PH{i}')
    key = (p['phase'], p['rv'], q['rb'], q['nr'], q['k'], q['cfi'], s['parity'])
    # El cero de R definido se distingue de la falta de varianza aun si D11 vale cero.
    ratio = Fraction(g.final) / Fraction(g.initial)
    # D11 ya participa en D1. La cota L usa cada componente una sola vez.
    lower = Fraction(q['n0']*m['d0'] + q['n1']*m['d1'], bits)
    values = (None if g.r is None else Fraction(g.r), g.c, ratio, m['t01'], s['t23b'],
              s['t11b'], g.p11b, m['d0'], m['d1'], s['d11b'], lower)
    return Reading(bool(j['accepted']), key, dict(zip(FIELDS, values, strict=True)), bits, g)


@dataclass(frozen=True)
class Crosses:
    """Conteos dependientes por indicador con medio punto en caso de empate."""
    wins: int
    ties: int
    losses: int

    @property
    def total(self):
        return self.wins + self.ties + self.losses

    @property
    def score(self):
        return Fraction(2*self.wins + self.ties, 2*self.total) if self.total else None

    def __str__(self):
        return f'{self.wins}/{self.ties}/{self.losses}'


def sign(x, y=0):
    """Conserva ambos sentidos y el empate sin tolerancia."""
    return int(x > y) - int(x < y)


def compare(field, hits, misses):
    """D y L favorecen el menor valor. Los ausentes no generan empates."""
    counts = Counter()
    for hit, miss in product(hits, misses):
        if hit is not None and miss is not None:
            counts[sign(miss, hit) if field in D else sign(hit, miss)] += 1
    return Crosses(counts[1], counts[0], counts[-1])


@dataclass(frozen=True)
class Stratum:
    """Incluso un estrato de una sola clase conserva todos sus indices de pareja."""
    key: tuple
    hits: tuple
    misses: tuple
    crosses: dict
    halves: Counter


def stratify(pairs):
    """Cruza solo primeras fiables del mismo brazo, reinicio y siete coordenadas."""
    groups = defaultdict(lambda: ([], []))
    for pair in pairs:
        if pair.first is not None:
            groups[pair.first.key][int(not pair.first.ok)].append(pair)
    strata = []
    for key, (hits, misses) in sorted(groups.items()):
        crosses = {k: compare(k, [p.first.values[k] for p in hits], [p.first.values[k] for p in misses])
                   for k in FIELDS}
        halves = Counter(tuple(sign(b.first.values[k], a.first.values[k]) for k in ('D0B', 'D1B', 'L'))
                         for a, b in product(hits, misses))
        strata.append(Stratum(key, tuple(p.j for p in hits), tuple(p.j for p in misses), crosses, halves))
    return tuple(strata)


@dataclass(frozen=True)
class Evidence:
    """La mediana incluye tambien fallos de estratos sin acierto comparable."""
    failure_median: Fraction
    score: Fraction

    @property
    def joint(self):
        """Ambos limites se deben cumplir en el mismo reinicio."""
        return self.failure_median < 1 and self.score > HALF


@dataclass(frozen=True)
class Session:
    """Un brazo conserva ademas el resultado de las 48 parejas de su reinicio."""
    name: str
    mode: int
    inv: int
    arm: str
    pairs: tuple
    whole: bool
    strata: tuple

    @property
    def firsts(self):
        return [p.first for p in self.pairs if p.first is not None]

    @property
    def perfect(self):
        return len(self.pairs) == PER_ARM and all(p.ok for p in self.pairs)

    def score(self, field):
        """Una primera fiable sin R impide puntuar R aun en un estrato puro."""
        if any(x.values[field] is None for x in self.firsts):
            return None
        return average(s.crosses[field].score for s in self.strata)

    @property
    def evidence(self):
        """La ausencia de comparacion no se traduce en un voto negativo."""
        score = self.score('R')
        if score is None:
            return None
        failures = center(x.values['R'] for x in self.firsts if not x.ok)
        require(failures is not None, 'puntuacion sin fallos fiables')
        return Evidence(failures, score)


def analyze(name, row, technical=False):
    """Mantiene el plan incluso si una pareja no tiene ninguna asignacion fiable."""
    mode, inv = row['mode'], row['inv']
    require(mode in MODES and inv in (0, 1), 'modo o inversion inesperados')
    observations = wire.unpack(row)
    require(len(observations) == SLOTS-CALIBRATION == 2*PAIRS, 'faltan posiciones G1')
    arms = {arm: [] for arm in ARMS}
    for j in range(PAIRS):
        i = CALIBRATION + 2*j
        weighted = wire.weighted(j, inv)
        a, b = (measure(row, i+d, observations[2*j+d], weighted) for d in range(2))
        parity = ((j >> 1) ^ (j >> 2) ^ (mode-2)) & 1
        require(row['span'][i]['parity'] == row['span'][i+1]['parity'] == parity,
                f'paridad s8 inesperada en pareja {j}')
        used = bool(row['join'][i+1]['used'])
        require(not row['join'][i]['used'] and (not used or (a is not None and not a.ok and b is not None)),
                f'suma incompatible en pareja {j}')
        arms[ARMS[int(weighted)]].append(Pair(j, parity, a, b, used))
    whole = all(p.ok for pairs in arms.values() for p in pairs)
    sessions = {}
    for arm, pairs in arms.items():
        require(Counter(p.parity for p in pairs) == {0: PER_ARM//2, 1: PER_ARM//2},
                'cobertura de paridad incompleta')
        strata = () if technical else stratify(pairs)
        sessions[arm] = Session(name, mode, inv, arm, tuple(pairs), whole, strata)
    return sessions


def repetition(blocks):
    """Verifica cobertura primero y luego aplica el criterio conjunto a cada bloque."""
    require(len(blocks) == 2, 'se requieren los dos bloques')
    if any(len(block) != len(ORDER) or any(v is None for v in block) for block in blocks):
        return MISSING
    for block in blocks:
        require(all(isinstance(v.score, Fraction) and isinstance(v.failure_median, Fraction)
                    and 0 <= v.score <= 1 and v.failure_median >= 0 for v in block),
                'evidencia de R invalida')
        if sum(v.joint for v in block) < 3:
            return 'FAIL'
        for mode in MODES:
            if average(v.score for m, v in zip(ORDER, block, strict=True) if m == mode) <= HALF:
                return 'FAIL'
    return 'PASS'


def medians(rows):
    """Las columnas distintas de R conservan las lecturas con varianza nula."""
    return {k: center(x.values[k] for x in rows) for k in FIELDS}


def quantization(rows):
    """Contrasta la cuantizacion U y W en sombra sobre componentes identicas."""
    totals = Counter()
    for x in rows:
        g = x.observation
        tail_u, tail_w = (bool(g.flags & mask) for mask in (wire.TAIL_U, wire.TAIL_W))
        totals.update(E=x.bits, zero_u=g.zero_u, zero_w=g.zero_w, new=g.z_plus,
                      recovered=g.z_minus, clip_u=g.clip_u, clip_w=g.clip_w,
                      clipped_u=int(g.clip_u > 0), clipped_w=int(g.clip_w > 0),
                      both=int(g.clip_u > 0 and g.clip_w > 0),
                      tail_u=int(tail_u), tail_w=int(tail_w), tail_both=int(tail_u and tail_w),
                      tail_new=int(bool(g.flags & wire.TAIL_PLUS)),
                      null=int(bool(g.flags & wire.NULL_GAIN)), undefined=int(g.r is None))
    require(totals['zero_u'] + totals['new'] == totals['zero_w'] + totals['recovered'],
            'balance de ceros incompatible')
    return totals


def quality(name, route, rows):
    """Distingue recuentos de componentes y sucesos por lectura con asignacion."""
    t = quantization(rows)
    print('calidad', name, route, 'fiables', len(rows), 'R_indefinida', t['undefined'],
          'medianas', *(fmt(v) for v in medians(rows).values()))
    if rows:
        print('cuantizacion', name, route, 'E', t['E'], 'ceros_U_W_nuevos_recuperados',
              t['zero_u'], t['zero_w'], t['new'], t['recovered'], 'recortes_U_W', t['clip_u'], t['clip_w'],
              'lecturas_recorte_U_W_ambos', t['clipped_u'], t['clipped_w'], t['both'],
              'cola_recorte_U_W_ambos_Z+_gNula', t['tail_u'], t['tail_w'], t['tail_both'], t['tail_new'], t['null'])


def coverage(name, sessions, expected):
    """Mantiene todas las oportunidades validadas y separa los vetos del lector."""
    pairs = [p for r in sessions for p in r.pairs]
    first = [p.first for p in pairs if p.first is not None]
    alone = [p.second for p in pairs if p.second is not None and not p.used]
    combined = [p.second for p in pairs if p.used]
    absent = [sum(p.first is None for p in pairs), sum(p.second is None for p in pairs)]
    require(len(pairs) == len(sessions)*PER_ARM == len(first) + absent[0]
            == len(alone) + len(combined) + absent[1], 'faltan oportunidades en el informe')
    print('cobertura', name, 'reinicios', f'{len(sessions)}/{expected}', 'parejas', len(pairs),
          'sin_verificar', PER_ARM*(expected-len(sessions)), 'ausencias_primera_segunda_ambas',
          *absent, sum(p.first is p.second is None for p in pairs), 'directas_recuperadas_perdidas',
          sum(p.direct for p in pairs), sum(p.ok and not p.direct for p in pairs), sum(not p.ok for p in pairs),
          'rescates_sola_suma', *(sum(p.ok and not p.direct and p.used == used for p in pairs)
                                  for used in (False, True)))
    quality(name, 'todas', first + alone + combined)
    for route, rows in (('primera', first), ('sola', alone), ('suma', combined)):
        for ok, label in ((True, 'acierto'), (False, 'fallo')):
            quality(name, route + '_' + label, [x for x in rows if x.ok == ok])


def detail(r):
    """Lista las parejas de cada estrato y los cruces sin mezclar denominadores."""
    name = f'{r.name}/{r.arm}'
    for s in r.strata:
        print('estrato', name, 'fase_RV_rb_nr_K_CFI_paridad', *s.key,
              'j_acierto', s.hits, 'j_fallo', s.misses, 'cruces', len(s.hits)*len(s.misses),
              'favor_empate_contra', *(str(s.crosses[k]) for k in FIELDS))
    missing = [p.j for p in r.pairs if p.first is not None and p.first.values['R'] is None]
    print('primeras', name, 'j_sin_asignacion', [p.j for p in r.pairs if p.first is None],
          'j_R_indefinida', missing, 'j_perdida_pareja', [p.j for p in r.pairs if not p.ok])
    evidence = r.evidence
    if evidence is None:
        reason = 'R_indefinida' if missing else 'sin_estrato_mixto' if r.firsts else 'sin_primera_fiable'
        print('R_sin_contraste', name, reason)
    else:
        print('R_reinicio', name, 'mediana_fallos', evidence.failure_median, fmt(evidence.failure_median),
              'puntuacion', evidence.score, fmt(evidence.score), 'ambas_condiciones', int(evidence.joint))


def tally(values):
    """Muestra los tres signos aun en grupos sin un solo cruce."""
    c = Counter(values)
    return f'{c[1]}/{c[0]}/{c[-1]}'


def halves(name, sessions, expected):
    """Diagnostico prospectivo de L frente a cada mitad, sin voto de seleccion."""
    counts = Counter()
    comparable, absent = [], []
    for r in sessions:
        for s in r.strata:
            counts.update(s.halves)
        if r.score('L') is None:
            absent.append(r.name)
        else:
            comparable.append(r)
    disagreements = Counter({key: n for key, n in counts.items() if key[0]*key[1] < 0})
    print('mitades', name, 'reinicios', f'{len(comparable)}/{expected}',
          'sin_contraste', absent, 'cruces', counts.total(),
          'empate_D0_o_D1', sum(n for (a, b, _), n in counts.items() if a*b == 0),
          'opuestos', disagreements.total(), 'D0_D1_L_favor_empate_contra',
          *(tally(key[i] for key in disagreements.elements()) for i in range(3)))
    for k in ('D0B', 'D1B'):
        deltas = [r.score('L') - r.score(k) for r in comparable]
        delta = average(deltas)
        print('diferencia', name, 'L-'+k, 'media_disponible', fmt(delta),
              'exacta', MISSING if delta is None else delta, 'reinicios_sube_empata_baja',
              tally(sign(v) for v in deltas))


def contrast(name, sessions, expected):
    """Las ternas brutas no sustituyen la media de estratos y despues de reinicios."""
    strata = [s for r in sessions for s in r.strata]
    mixed = [s for s in strata if s.hits and s.misses]
    firsts = [x for r in sessions for x in r.firsts]
    n_hits, n_misses = sum(len(s.hits) for s in mixed), sum(len(s.misses) for s in mixed)
    hits = sum(x.ok for x in firsts)
    comparable = sum(len(s.hits)*len(s.misses) for s in mixed)
    require(sum(len(s.hits) for s in strata) == hits
            and sum(len(s.misses) for s in strata) == len(firsts)-hits, 'estratos incompletos')
    evidence = [e for r in sessions if (e := r.evidence) is not None]
    print('contraste', name, 'mixtos', f'{len(mixed)}/{len(strata)}',
          'aciertos_fallos_comparables', n_hits, n_misses, 'sin_contraparte',
          hits-n_hits, len(firsts)-hits-n_misses, 'cruces_dependientes', comparable,
          'R_indefinida', sum(x.values['R'] is None for x in firsts),
          'R_evaluables', f'{len(evidence)}/{expected}', 'R_ambas_condiciones', sum(e.joint for e in evidence))
    for k in FIELDS:
        scores = [v for r in sessions if (v := r.score(k)) is not None]
        mean = average(scores)
        crosses = Crosses(*(sum(getattr(s.crosses[k], field) for s in mixed)
                            for field in ('wins', 'ties', 'losses')))
        print('indicador', name, k, 'cruces', f'{crosses.total}/{comparable}', str(crosses),
              'reinicios', f'{len(scores)}/{expected}', 'media_disponible', fmt(mean),
              'exacta', MISSING if mean is None else mean,
              'media_completa', fmt(mean) if len(scores) == expected else MISSING)
    halves(name, sessions, expected)


def whole_sessions(name, sessions):
    """Compara medianas de primeras por sesion solo dentro del mismo bloque y modo."""
    require(len({(r.name.split('/')[0], r.mode, r.arm) for r in sessions}) <= 1,
            'mezcla de bloques, modos o brazos en el contraste de sesiones')
    for label, field in (('reinicio', 'whole'), ('brazo', 'perfect')):
        groups = [[r for r in sessions if getattr(r, field) == ok] for ok in (True, False)]
        comparable = [(a, b) for a, b in product(*groups) if a.firsts and b.firsts]
        print('sesiones', name, label, 'completas_con_perdidas', *map(len, groups),
              'comparaciones', len(groups[0])*len(groups[1]), 'con_primeras', len(comparable))
        for r in sessions:
            print('medianas_sesion', name, label, r.name, 'completa' if getattr(r, field) else 'con_perdidas',
                  'primeras', len(r.firsts), 'R_indefinida', sum(x.values['R'] is None for x in r.firsts),
                  *(fmt(v) for v in medians(r.firsts).values()))
        for a, b in comparable:
            ma, mb = medians(a.firsts), medians(b.firsts)
            print('sesiones_comparables', name, label, a.name, b.name, 'favor_empate_contra',
                  *(str(compare(k, [ma[k]], [mb[k]])) for k in FIELDS))


def summary(name, sessions, expected, technical=False, cell=False):
    """El control comparte recuentos y medianas pero siempre queda fuera del contraste."""
    for arm in ARMS:
        label = f'{name}/{arm}'
        group = [s[arm] for s in sessions]
        coverage(label, group, expected)
        if not technical:
            contrast(label, group, expected)
            if cell:
                whole_sessions(label, group)


def report(paths):
    """Reutiliza todos los vetos del lector sin usar su seleccion como prueba de R."""
    import gain_host as host
    import gain_metrics as reader

    paths = tuple(map(Path, paths))
    names = tuple(p.name for p in paths)
    technical = names == (host.CONTROL,)
    require(technical or (names == host.SERIES and paths[0].resolve() == paths[1].with_name(names[0]).resolve()),
            'se requiere el control solo o los dos bloques en orden y en la misma carpeta')
    require(tuple(map(int, host.ORDER)) == ORDER and (CALIBRATION, PAIRS, SLOTS) == (8, 48, 104),
            'diseno incompatible con el protocolo GAIN')
    if technical:
        inputs = (reader.read_series(paths[0]),)
    else:
        # evaluate abre A y B juntos para aplicar tambien la reserva entre bloques.
        inputs, _ = reader.evaluate(paths[-1])

    print('GAIN control tecnico fuera del contraste' if technical else 'GAIN asociacion de dispersion')
    print('Tras calibrar. Medianas por lectura y orden de indicadores', *FIELDS)
    print('C T P11B D L en unidades de 0.0001. D mide dispersion antes del peso y no es EVM.')
    print('L pondera D0B y D1B por componentes sin sumar D11B. Es un diagnostico secundario.')
    print('Cuantizacion U y W sobre las mismas componentes. El desenlace solo pertenece al brazo aplicado.')
    print('Cola por lectura. Los recortes de ambos son una interseccion de lecturas, no de componentes.')
    if not technical:
        print('Cruces dependientes. Favorable si el acierto supera al fallo excepto D y L, donde es menor.')
        print('Medias con igual peso por estrato mixto y despues por reinicio. Fracciones exactas para decidir.')
        print('Los cruces de R disponibles se cuentan aun si falta otra R y se anula la puntuacion del reinicio.')
        print('R requiere 8 reinicios evaluables. Mediana de fallos menor que 1 y puntuacion mayor que 0.5')
        print('juntas en al menos 3 de 4 por bloque y media mayor que 0.5 por modo en cada bloque.')
        print('Principal U. W descriptivo por separado. La asociacion no selecciona W ni demuestra continuidad.')
        print('Sesiones completas por reinicio de 48 parejas o por brazo de 24 dentro de bloque y modo.')
    all_sessions, blocks = [], []
    complete = True
    for path, (data, invalid) in zip(paths, inputs, strict=True):
        order = tuple(map(int, data['order']))
        inversions = tuple(map(int, host.INVERSIONS[path.name]))
        require(order == (MODES if technical else ORDER) and set(invalid) <= set(range(len(order))),
                'orden o indices de veto inesperados')
        print('archivo', path.name, 'imagen', data['sha256'])
        sessions, votes = [], []
        for i, (mode, inv) in enumerate(zip(order, inversions, strict=True)):
            name = f'{path.stem}/S{i+1}'
            phase = 2*(mode-2)
            print('reinicio', name, 'modo', mode, 'inv', inv, 'fase_RV',
                  f'{phase}/{RV[phase]}', f'{phase+4}/{RV[phase+4]}')
            if i in invalid:
                complete = False
                print('excluido', name, invalid[i], 'sin_verificar_por_brazo', PER_ARM, 'calidad', MISSING)
                votes.append(None)
                continue
            row = data['sessions'][i]
            require((row['mode'], row['inv']) == (mode, inv), 'modo o inversion incompatible')
            session = analyze(name, row, technical)
            sessions.append(session)
            if not technical:
                for arm in ARMS:
                    detail(session[arm])
                votes.append(session['U'].evidence)
            summary(name, [session], 1, technical)
        summary(path.stem, sessions, len(order), technical)
        if technical:
            print('Control tecnico GAIN', result(complete), 'sin dictamen de asociacion')
            return complete
        for mode in MODES:
            group = [s for s in sessions if s['U'].mode == mode]
            summary(f'{path.stem}/M{mode}', group, order.count(mode), cell=True)
        blocks.append(votes)
        all_sessions.extend(sessions)

    for mode in MODES:
        group = [s for s in all_sessions if s['U'].mode == mode]
        summary(f'ambos/M{mode}', group, len(blocks)*ORDER.count(mode))
    summary('ambos', all_sessions, len(blocks)*len(ORDER))
    print('Integridad para calidad GAIN', result(complete))
    print('Asociacion principal R primeras U', repetition(blocks))
    return complete


def self_test():
    """El banco de aritmetica y clasificacion en memoria no genera evidencia fisica."""
    import unittest
    import gain_quality_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(gain_quality_test)
    require(suite.countTestCases() > 0, 'sin pruebas de calidad GAIN')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) not in (1, 2):
        sys.exit('gain_quality.py --self-test | gaincheck.json | gain_a.json gain_b.json')
    try:
        passed = self_test() if args == ['--self-test'] else report(args)
        sys.exit(0 if passed else 2)
    except (OSError, *ERRORS) as exc:
        reason = exc if isinstance(exc, ValueError) else 'Revisar los registros locales.'
        print('Diagnostico GAIN no verificable.', reason)
        sys.exit(2)
