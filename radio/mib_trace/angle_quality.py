# SPDX-License-Identifier: AGPL-3.0-or-later
"""Diagnostico local de ANGLE sobre los reinicios admitidos por el lector comun."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from itertools import product
from math import atan2, fsum, hypot
from pathlib import Path
from statistics import median
import sys

from angle_wire import NAMES as SITES, admitted
from confirmhold_metrics import CALIBRATION, PAIRS, SLOTS, result
from margin_host import require
from truth_metrics import ERRORS, RV


MODES = (2, 3)
ZONES = ('0A', '0B', '1A', '1B', '11A', '11B')
P = tuple('P' + site for site in SITES)
T = tuple('T' + site for site in SITES)
D = tuple('D' + zone for zone in ZONES)
PILOTS = ('T01B', 'T23B', 'T11B')
SPREAD = ('D0B', 'D1B', 'D11B')
HISTORY = (*PILOTS, *SPREAD, 'F01', 'F23', 'G', 'Z', 'P01B', 'P23B', 'P11B')
FIELDS = (*P, *T, *D, 'F01', 'F23', 'G', 'Z')
SIGNS = (1, 0, -1)
MISSING = 'N/D'


def sign(x, y=0):
    """Compara enteros o fracciones sin tolerancias ni redondeo."""
    return int(x > y) - int(x < y)


def better(key, a, b):
    """Menor dispersion, giro absoluto y tasa de ceros son favorables."""
    return sign(b, a) if key in (*D, 'G', 'Z') else sign(a, b)


def fmt(value):
    """Solo el informe descriptivo redondea los resultados."""
    if value is None:
        return MISSING
    return f'{float(value):.8f}'.rstrip('0').rstrip('.')


def center(values):
    """La mediana conserva las medias de dos enteros como fracciones."""
    values = [Fraction(v) for v in values]
    return median(values) if values else None


def tally(values):
    """Muestra separadamente los tres signos incluido el cero."""
    c = Counter(values)
    return '/'.join(str(c[k]) for k in SIGNS)


def change(a, b):
    """La direccion de B menos A usa el producto con el conjugado de A."""
    x, y = a
    u, v = b
    return x*u + y*v, x*v - y*u


def circular(vectors):
    """Promedia direcciones unitarias y separa las indefinidas del angulo cero."""
    present = [(x, y) for x, y in vectors if x or y]
    if not present:
        return 0, None, None
    angles = [abs(atan2(y, x)) for x, y in present]
    xsum = fsum(x / hypot(x, y) for x, y in present)
    ysum = fsum(y / hypot(x, y) for x, y in present)
    direction = 1000 * atan2(ysum, xsum) if xsum or ysum else None
    return len(present), 1000 * median(angles), direction


@dataclass(frozen=True)
class Reading:
    """Las magnitudes pertenecen a esta lectura antes de la suma."""
    ok: bool
    metrics: dict
    vectors: tuple
    zero: int
    bits: int
    turn: int


@dataclass(frozen=True)
class Pair:
    """Incluso las ausencias mantienen su posicion y paridad programadas."""
    j: int
    parity: int
    first: Reading | None
    second: Reading | None
    used: bool

    @property
    def direct(self):
        """Solo la aceptacion primaria de la primera cuenta como directa."""
        return self.first is not None and self.first.ok

    @property
    def ok(self):
        """Una aceptacion en cualquier posicion recupera una sola pareja."""
        return self.direct or (self.second is not None and self.second.ok)


def measure(row, i, vectors):
    """Vincula las seis proyecciones a las medidas Y1 del mismo turno."""
    j, p, q, m, z = (row[k][i] for k in ('join', 'ph', 'qual', 'smt', 'span'))
    require(z['b'] == 1 and j['trust'] == p['grant'] == (vectors is not None),
            'asignacion AG1 o brazo incorrecto')
    if vectors is None:
        require(not (j['accepted'] or j['used']), 'decision sin asignacion')
        return None
    require(len(vectors) == len(SITES), 'faltan referencias de AG1')
    bits = q['n0'] + q['n1']
    require(0 <= m['zero'] <= bits and bits > 0, 'total de componentes incompatible')
    t = (q['t01'], m['t01'], z['t23a'], z['t23b'], z['t11a'], z['t11b'])
    d = (q['d0'], m['d0'], q['d1'], m['d1'], z['d11a'], z['d11b'])
    values = (*(x for x, _ in vectors), *t, *d, q['f01'], q['f23'],
              abs(q['angle']), Fraction(m['zero'], bits))
    return Reading(bool(j['accepted']), dict(zip(FIELDS, values, strict=True)),
                   vectors, m['zero'], bits, q['angle'])


def first_strata(row):
    """Devuelve solo indices Y1 para poder comprobar el diseno en las series sin AG1."""
    groups = defaultdict(lambda: ([], []))
    for i in range(CALIBRATION, SLOTS, 2):
        p, q, j, z = (row[k][i] for k in ('ph', 'qual', 'join', 'span'))
        require(z['b'] == 1 and not j['used'], 'primera fuera del brazo B')
        if j['trust']:
            key = (p['phase'], p['rv'], q['rb'], q['nr'], q['k'], q['cfi'], z['parity'])
            groups[key][int(not j['accepted'])].append(i)
    return groups


@dataclass(frozen=True)
class Score:
    """Cada coordenada es una concordancia exacta con medio punto por empate."""
    p: Fraction
    t: Fraction
    d: Fraction

    @property
    def delta(self):
        """Unicamente esta diferencia decide el contraste principal."""
        return self.p - self.t

    def __str__(self):
        """La decision se puede reconstruir incluso si redondea a cero."""
        return (f'P {self.p} T {self.t} D {self.d} P-T {self.delta} '
                f'D-T {self.d-self.t} P-D {self.p-self.d} decimal_P-T {fmt(self.delta)}')


def mean_score(scores):
    """Agrega solo un nivel de la jerarquia con pesos iguales."""
    scores = list(scores)
    if not scores:
        return None
    return Score(*(Fraction(sum(getattr(s, k) for s in scores), len(scores)) for k in 'ptd'))


def signs(hit, miss):
    """Conserva el signo de cada orden para distinguir desacuerdos y empates."""
    return tuple(better(k, hit[k], miss[k]) for k in ('P11B', 'T11B', 'D11B'))


def score(crosses):
    """Usa puntos dobles enteros antes de dividir por dos veces los cruces."""
    n = crosses.total()
    if not n:
        return None
    return Score(*(Fraction(sum((1 + key[i]) * count for key, count in crosses.items()), 2*n)
                   for i in range(3)))


@dataclass(frozen=True)
class Stratum:
    """Se conservan los estratos sin contraparte y sus denominadores."""
    key: tuple
    hits: int
    misses: int
    crosses: Counter

    @property
    def value(self):
        """Un estrato de una sola clase no aporta ningun punto."""
        return score(self.crosses)


def compare(groups, readings):
    """Forma los cruces dentro de cada estrato sin combinar dos reinicios."""
    results = []
    for key, (hits, misses) in sorted(groups.items()):
        require(all(readings[i].ok for i in hits) and all(not readings[i].ok for i in misses),
                'desenlace incompatible en estrato')
        c = Counter(signs(readings[i].metrics, readings[j].metrics) for i, j in product(hits, misses))
        results.append(Stratum(key, len(hits), len(misses), c))
    return tuple(results)


@dataclass(frozen=True)
class Session:
    """El diagnostico tecnico no genera cruces ni participa en las medias."""
    mode: int
    pairs: tuple
    strata: tuple

    @property
    def value(self):
        """Cada estrato mixto pesa lo mismo sin importar su numero de cruces."""
        return mean_score(s.value for s in self.strata if s.crosses)

    @property
    def perfect(self):
        """La clasificacion de sesion completa usa las 48 parejas programadas."""
        return len(self.pairs) == PAIRS and all(p.ok for p in self.pairs)

    @property
    def firsts(self):
        """Conserva todas las primeras fiables aunque falte la segunda."""
        return [p.first for p in self.pairs if p.first is not None]


def analyze(row, technical=False):
    """Recibe solo filas admitidas y reproduce la vinculacion antes del calculo."""
    indices = range(CALIBRATION, SLOTS)
    readings = {i: measure(row, i, vectors)
                for i, vectors in zip(indices, admitted(row), strict=True)}
    pairs = []
    for j, i in enumerate(indices[::2]):
        a, b = readings[i], readings[i+1]
        parity = row['span'][i]['parity']
        require(parity == row['span'][i+1]['parity'] == (((j >> 1) ^ (j >> 2) ^ (row['mode']-2)) & 1),
                'paridad s8 inesperada')
        used = bool(row['join'][i+1]['used'])
        require(not used or (a is not None and not a.ok and b is not None), 'suma sin dos fuentes')
        pairs.append(Pair(j, parity, a, b, used))
    require(len(pairs) == PAIRS, 'faltan parejas')
    strata = () if technical else compare(first_strata(row), readings)
    return Session(row['mode'], tuple(pairs), strata)


def show_crosses(name, crosses):
    """La tabla conjunta conserva los 27 casos y todos los empates marginales."""
    print('cruces', name, crosses.total(), 'P_T_D_favor_empate_contra',
          *(tally(k[pos] for k in crosses.elements()) for pos in range(3)))
    for t in SIGNS:
        print('orden', name, 'T', t, 'D_favor_empate_contra',
              *('/'.join(str(crosses[p, t, d]) for p in SIGNS) for d in SIGNS))
    for label, subset in (('todos', crosses),
                          ('opuestos_T_D', Counter({k: n for k, n in crosses.items() if k[1]*k[2] < 0}))):
        counts = Counter()
        for (p, t, _), n in subset.items():
            counts.update({(p, t): n})
        print('cambios_P', name, label, subset.total(), 'corrige_invierte', counts[1, -1], counts[-1, 1],
              'T_empata_P_favor_empate_contra', *(counts[p, 0] for p in SIGNS),
              'P_empata_T_favor_contra', counts[0, 1], counts[0, -1])


def main_table(name, sessions, expected):
    """Expone por separado las medias disponibles, las completas y los recuentos brutos."""
    strata = [s for r in sessions for s in r.strata]
    values = [v for r in sessions if (v := r.value) is not None]
    first = [x for r in sessions for x in r.firsts]
    counts = Counter()
    for s in strata:
        counts.update(s.crosses)
    a = sum(s.hits for s in strata if s.crosses)
    b = sum(s.misses for s in strata if s.crosses)
    x = sum(s.hits for s in strata if not s.crosses)
    y = sum(s.misses for s in strata if not s.crosses)
    require(a + x == sum(r.ok for r in first) and a+b+x+y == len(first),
            'primeras fiables sin clasificar')
    print('principal', name, 'reinicios', f'{len(values)}/{expected}', 'mixtos',
          f'{sum(bool(s.crosses) for s in strata)}/{len(strata)}',
          'acierto_fallo_comparables', a, b, 'sin_contraparte', x, y,
          'cruces', counts.total(), 'reinicios_P-T', tally(sign(v.delta) for v in values),
          'reinicios_D-T', tally(sign(v.d, v.t) for v in values), 'reinicios_P-D', tally(sign(v.p, v.d) for v in values))
    mean = mean_score(values)
    print('media_disponible', name, mean or MISSING, 'completa', mean if len(values) == expected else MISSING)
    show_crosses(name, counts)


def repetition(blocks, order):
    """Aplica las cuatro medias de modo, las dos de bloque y los votos sin redondear."""
    require(order == (2, 3, 2, 3) and len(blocks) == 2, 'diseno principal incompatible')
    if any(len(block) != len(order) or any(v is None for v in block) for block in blocks):
        return MISSING
    for block in blocks:
        require(all(isinstance(v, Fraction) for v in block), 'diferencia no exacta')
        if sum(block) <= 0 or sum(v > 0 for v in block) < 3:
            return 'FAIL'
        for mode in MODES:
            if sum(v for m, v in zip(order, block, strict=True) if m == mode) <= 0:
                return 'FAIL'
    return 'PASS'


def medians(rows, keys):
    """Devuelve las medianas por lectura de los indicadores solicitados."""
    return {k: center(r.metrics[k] for r in rows) for k in keys}


def quality(name, label, batch):
    """Los vectores nulos cuentan en P y T pero no en las direcciones."""
    rows = [r for r in batch if r is not None]
    if not rows:
        print('calidad', name, label, f'0/{len(batch)}', MISSING)
        return
    zero = sum(r.zero for r in rows)
    bits = sum(r.bits for r in rows)
    print('calidad', name, label, f'{len(rows)}/{len(batch)}', 'ceros/E', f'{zero}/{bits}',
          'signo_G_original', tally(sign(r.turn) for r in rows), 'medianas',
          *(fmt(v) for v in medians(rows, FIELDS).values()))
    vectors = list(zip(*(r.vectors for r in rows), strict=True))
    for i in range(0, len(SITES), 2):
        vectors.append([change(a, b) for a, b in zip(vectors[i], vectors[i+1], strict=True)])
    turns = [circular(col) for col in vectors]
    print('angulos', name, label, 'definidos_abs_direccion_mrad',
          *(f'{n}/{fmt(absolute)}/{fmt(direction)}' for n, absolute, direction in turns),
          'indefinidos', *(len(rows)-n for n, _, _ in turns))


def counts(pairs):
    """Todas las oportunidades verificadas permanecen en las tasas de cobertura."""
    return (len(pairs), sum(p.first is not None for p in pairs), sum(p.direct for p in pairs),
            sum(p.ok for p in pairs))


def describe(name, sessions, expected, technical=False):
    """Distingue ausencias, segundas con y sin suma y rescates de la segunda."""
    pairs = [p for r in sessions for p in r.pairs]
    print('cobertura', name, 'reinicios', f'{len(sessions)}/{expected}', 'parejas_sin_verificar',
          PAIRS*(expected-len(sessions)), 'turnos_fiables1_aciertos1_parejasOK', *counts(pairs),
          'ausentes1', sum(p.first is None for p in pairs), 'ausentes2', sum(p.second is None for p in pairs),
          'ambas_ausentes', sum(p.first is p.second is None for p in pairs))
    routes = {'primera': [p.first for p in pairs if p.first is not None],
              'sola': [p.second for p in pairs if p.second is not None and not p.used],
              'suma': [p.second for p in pairs if p.used]}
    for route, rows in routes.items():
        print('ruta', name, route, 'aciertos_fallos', sum(r.ok for r in rows), sum(not r.ok for r in rows))
    if technical:
        quality(name, 'todas', [r for p in pairs for r in (p.first, p.second)])
        return
    for route, rows in routes.items():
        for ok, label in ((True, 'aciertos'), (False, 'fallos')):
            quality(name, route + '_' + label, [r for r in rows if r.ok == ok])
    for label, group in (('recuperadas', [p for p in pairs if p.ok]),
                         ('solo_segunda', [p for p in pairs if p.ok and not p.direct]),
                         ('perdidas', [p for p in pairs if not p.ok])):
        print('parejas', name, label, len(group), 'sumas', sum(p.used for p in group))
        quality(name, label + '_primera', [p.first for p in group])
        quality(name, label + '_segunda', [p.second for p in group])
    main_table(name, sessions, expected)


def changes(metrics):
    """Los empates de T y D tienen categorias propias independientes."""
    t = [sign(metrics[b], metrics[a]) for a, b in zip(T[::2], T[1::2], strict=True)]
    d = [sign(metrics[b], metrics[a]) for a, b in zip(D[::2], D[1::2], strict=True)]
    return ('empate' if 0 in d else d.count(1),
            'empate' if 0 in t else 'suben' if t.count(1) == 3 else 'resto')


def pilot_changes(name, sessions):
    """Reproduce el contraste A frente a B sobre la misma primera lectura de confianza."""
    cells = defaultdict(list)
    votes = ([], [])
    for r in sessions:
        extremes = {0: [], 3: []}
        for pair in r.pairs:
            if pair.first is None:
                continue
            d, t = changes(pair.first.metrics)
            cells[d, t].append(pair)
            if d in extremes:
                extremes[d].append(pair)
        a, b = extremes.values()
        if a and b:
            for ballots, k in zip(votes, (2, 3), strict=True):
                ballots.append(sign(Fraction(counts(a)[k], len(a)), Fraction(counts(b)[k], len(b))))
    require(sum(map(len, cells.values())) == sum(len(s.firsts) for s in sessions),
            'faltan primeras en el cruce D y T')
    for d in (0, 1, 2, 3, 'empate'):
        groups = [cells[d, t] for t in ('suben', 'empate', 'resto')]
        combined = [p for group in groups for p in group]
        print('cambios', name, 'D_mayor', d, 'total_T3_empateT_restoT',
              *('/'.join(map(str, (len(v), sum(p.direct for p in v), sum(p.ok for p in v))))
                for v in (combined, *groups)))
    print('extremos_D', name, 'reinicios_con_0_y_3', f'{len(votes[0])}/{len(sessions)}',
          'ganan_0_empate_3_inicial_pareja', *(tally(v) for v in votes))


def parity(name, sessions):
    """Conserva el calendario de PILOT_PARITY incluso sin primera de confianza."""
    pairs = [p for r in sessions for p in r.pairs]
    for k in (0, 1):
        group = [p for p in pairs if p.parity == k]
        print('paridad', name, k, *counts(group), 'ausencias', sum(p.first is None for p in group))
        position = [p for p in pairs if int(p.j % 8 not in (0, 1, 6, 7)) == k]
        print('posicion', name, '0167' if k == 0 else '2345', *counts(position))
    for j in range(8):
        print('j_mod8', name, j, *counts([p for p in pairs if p.j % 8 == j]))
    differences = []
    votes = ([], [])
    for r in sessions:
        groups = [[p for p in r.pairs if p.parity == k] for k in (0, 1)]
        a, b = map(counts, groups)
        require(a[0] == b[0] == PAIRS // 2, 'turnos de paridad incompletos')
        for ballots, k in zip(votes, (2, 3), strict=True):
            ballots.append(sign(a[k], b[k]))
        if a[1] and b[1]:
            keys = (*PILOTS, *SPREAD)
            m0, m1 = [medians([p.first for p in g if p.first is not None], keys) for g in groups]
            differences.append({k: m1[k]-m0[k] for k in keys})
    print('paridad_votos', name, 'ganan_0_empate_1_inicial_pareja', *(tally(v) for v in votes),
          'reinicios_mediana_1_menos_0', f'{len(differences)}/{len(sessions)}')
    for k in (*PILOTS, *SPREAD):
        delta = [row[k] for row in differences]
        print('paridad_delta', name, k, fmt(center(delta)), 'sube_empata_baja', tally(map(sign, delta)))
    modes = {r.mode for r in sessions}
    if len(modes) == 1:
        mode = next(iter(modes))
        expected = mode - 2
        hit = [sum(p.direct for p in pairs if p.parity == k) for k in (0, 1)]
        print('sentido_historico_paridad', name, 'favorecia', expected, 'iniciales', *hit,
              'coincide' if hit[expected] > hit[1-expected] else 'empate' if hit[0] == hit[1] else 'opuesto')


def historical(name, sessions):
    """PILOT_CHANGES cruza todas las primeras dentro del reinicio sin estratificar."""
    hits, misses, mixed, opposite, decisions = [], [], [], Counter(), []
    for r in sessions:
        a = [x.metrics for x in r.firsts if x.ok]
        b = [x.metrics for x in r.firsts if not x.ok]
        hits.extend(a)
        misses.extend(b)
        if a and b:
            mixed.append((a, b))
            c = Counter(signs(x, y) for x, y in product(a, b))
            opposite.update(c)
            v = score(c)
            decisions.append(sign(v.d, v.t))
    print('historico_sin_estratos', name, 'aciertos_fallos', len(hits), len(misses),
          'reinicios_mixtos', f'{len(mixed)}/{len(sessions)}', 'cruces', opposite.total(),
          'gana_D11_empate_T11', tally(decisions))
    show_crosses(name + '/sin_estratos', opposite)
    for k in HISTORY:
        deltas, ranks, votes = [], [], Counter()
        for a, b in mixed:
            deltas.append(center(r[k] for r in a) - center(r[k] for r in b))
            c = Counter(better(k, x[k], y[k]) for x, y in product(a, b))
            votes.update(c)
            ranks.append(Fraction(2*c[1] + c[0], 2*c.total()))
        require(votes.total() == opposite.total(), 'cruces historicos incoherentes')
        print('historico', name, k, 'mediana_acierto_fallo', fmt(center(r[k] for r in hits)),
              fmt(center(r[k] for r in misses)), 'votos', tally(better(k, x, 0) for x in deltas),
              'mediana_delta', fmt(center(deltas)), 'cruces', tally(votes.elements()),
              'mediana_concordancia', fmt(center(ranks)))


def whole_sessions(name, cells):
    """Cada cruce de sesiones se restringe al mismo bloque y modo."""
    groups = ([], [])
    comparisons = []
    eligible = 0
    for sessions in cells:
        require(len({r.mode for r in sessions}) <= 1, 'modos incompatibles para comparar sesiones')
        local = ([], [])
        for r in sessions:
            pos = int(not r.perfect)
            groups[pos].append(r)
            local[pos].append(r)
        for a, b in product(*local):
            eligible += 1
            if a.firsts and b.firsts:
                comparisons.append((medians(a.firsts, HISTORY), medians(b.firsts, HISTORY)))
    print('sesiones_enteras', name, 'perfectas_con_perdida', *map(len, groups),
          'sin_primeras_fiables', *(sum(not r.firsts for r in rows) for rows in groups),
          'cruces_medibles', f'{len(comparisons)}/{eligible}', 'sin_contraste' if not comparisons else '')
    for k in HISTORY:
        values = [center(center(x.metrics[k] for x in r.firsts) for r in rows if r.firsts) for rows in groups]
        votes = [better(k, a[k], b[k]) for a, b in comparisons]
        print('sesiones_indicador', name, k, *map(fmt, values), 'cruces', tally(votes))


def summary(name, sessions, expected):
    """Los contrastes auxiliares conservan sus propias unidades y denominadores."""
    describe(name, sessions, expected)
    pilot_changes(name, sessions)
    parity(name, sessions)
    historical(name, sessions)


def detail(name, session):
    """Incluye la geometria de todos los estratos incluso si solo hay una clase."""
    if session.value is None:
        print('sin_contraste', name, 'sin_estrato_mixto' if session.strata else 'sin_primera_fiable')
    for s in session.strata:
        print('estrato', name, 'fase_RV_rb_nr_K_CFI_paridad', *s.key, 'aciertos_fallos',
              s.hits, s.misses, 'cruces', s.crosses.total(), s.value or MISSING)
    summary(name, [session], 1)


def report(paths):
    """El informe solo usa datos auditados y mantiene el control fuera de la serie."""
    import angle_host as host
    from angle_metrics import read_series, scheduled

    paths = tuple(map(Path, paths))
    names = tuple(path.name for path in paths)
    technical = names == (host.CONTROL,)
    require(technical or (names == host.SERIES and len({p.resolve().parent for p in paths}) == 1),
            'se requiere el control solo o los dos bloques en orden')
    require((CALIBRATION, PAIRS, SLOTS) == (host.CALIBRATION, host.PAIRS, host.SLOTS),
            'diseno incompatible con CONFIRMHOLD')
    print('ANGLE control tecnico fuera del contraste' if technical else 'ANGLE serie principal')
    print('T P D F en unidades de 0.0001. G absoluto en mrad. Z fraccion de ceros. Medianas', *FIELDS)
    print('Angulos en mrad. Definidos, mediana absoluta y direccion circular en orden',
          *SITES, 'B-A01 B-A23 B-A11. Sin direccion si el vector es nulo.')
    print('Los triples de signos indican favorable, empate y contrario o positivo, cero y negativo.')
    if not technical:
        print('P y T mayores y D menor favorecen al acierto. Orden por T y D con ternas para P.')
        print('Principal por estrato y reinicio con pesos iguales. Todos los cruces son dependientes.')
        print('Historico descriptivo sin estratos. B continuo con 48 parejas. Sin decision alternativa A.')
        print('Cambios D y T con turnos, directas y parejas. Paridad y posicion con turnos, fiables, directas y parejas.')
        print('Fase, RV, posicion y paridad estan vinculadas. Sin inferencia causal o de conectividad.')
    blocks, cells, combined = [], [], []
    complete, calendar = True, True
    for path in paths:
        data, invalid = read_series(path)
        order = tuple(map(int, host.OUTPUTS[path.name]))
        require(tuple(map(int, data['order'])) == order, 'orden inesperado')
        print('archivo', path.name, 'imagen', data['sha256'])
        group, scores = [], []
        for i, mode in enumerate(order):
            name = f'{path.stem}/S{i+1}'
            phase = 2*(mode-2)
            print('reinicio', name, 'modo', mode, 'fase_RV', f'{phase}/{RV[phase]}', f'{phase+4}/{RV[phase+4]}')
            if i in invalid:
                complete = False
                print('excluido', name, invalid[i], 'sin_verificar', PAIRS, 'parejas. Calidad N/D')
                scores.append(None)
                continue
            row = data['sessions'][i]
            require(row['mode'] == mode, 'modo incompatible')
            session = analyze(row, technical)
            group.append(session)
            if technical:
                scheduled_row = scheduled(row)
                calendar = calendar and scheduled_row
                print('calendario_control', name, result(scheduled_row))
                describe(name, [session], 1, technical=True)
            else:
                detail(name, session)
                scores.append(session.value)
        if technical:
            describe(path.stem, group, len(order), technical=True)
            print('Control tecnico', result(complete and calendar), 'sin dictamen de repetibilidad')
            return complete and calendar
        blocks.append(scores)
        combined.extend(group)
        for mode in MODES:
            subset = [r for r in group if r.mode == mode]
            label = f'{path.stem}/M{mode}'
            cells.append(subset)
            summary(label, subset, order.count(mode))
            whole_sessions(label, [subset])
        summary(path.stem, group, len(order))
        whole_sessions(path.stem, cells[-len(MODES):])
    order = tuple(map(int, host.ORDER))
    for mode in MODES:
        summary(f'ambos/M{mode}', [r for r in combined if r.mode == mode], len(blocks)*order.count(mode))
    summary('ambos', combined, len(blocks)*len(order))
    whole_sessions('ambos', cells)
    print('Integridad para calidad', result(complete))
    for label, field in (('Repetibilidad secundaria de D11B inversa', 'd'), ('Repetibilidad principal de P11B', 'p')):
        deltas = [[getattr(v, field)-v.t if v is not None else None for v in block] for block in blocks]
        print(label, 'frente a T11B', repetition(deltas, order))
    return complete


def self_test():
    """Las pruebas de aritmetica y agrupacion no cuentan como recepcion."""
    import unittest
    import angle_quality_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(angle_quality_test)
    require(suite.countTestCases() > 0, 'sin pruebas de ANGLE')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) not in (1, 2):
        sys.exit('angle_quality.py --self-test | anglecheck.json | angle_a.json angle_b.json')
    try:
        passed = self_test() if args == ['--self-test'] else report(args)
        sys.exit(0 if passed else 2)
    except (OSError, *ERRORS):
        print('Diagnostico ANGLE no verificable. Revisar orden, control, imagen y registros locales.')
        sys.exit(2)
