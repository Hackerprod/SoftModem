# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contraste temporal descriptivo de las dos mitades del diagnostico MIDPOINT."""
from collections import Counter, defaultdict
from dataclasses import dataclass

from gain_quality import ARMS, center, fmt, sign
from margin_host import require
from twin_host import CALIBRATION, SLOTS
import twin_metrics as reader
from twin_sessions import INDICATORS, LABELS, accepted, difference, strata, vote


GAP = (SLOTS - CALIBRATION) // 2
PLANNED = reader.COMPARISONS // 2
EXCLUDED = ('solo_inicial', 'solo_final', 'ninguna', 'incompatible', 'sin_verificar')
TRANSITIONS = ('ambos_aciertos', 'perdidas', 'recuperaciones', 'ambos_fallos')


@dataclass(frozen=True)
class Schedule:
    """Cada PH inicial de comparacion figura en una sola pareja o en una exclusion."""
    pairs: tuple
    omitted: dict

    def coverage(self):
        """Cuenta asignaciones antes de exigir que coincidan las dos geometrias."""
        counts = Counter({k: len(self.omitted.get(k, ())) for k in EXCLUDED})
        require(counts.total() + len(self.pairs) == PLANNED, 'plan temporal incompleto')
        both = len(self.pairs) + counts['incompatible']
        counts.update(previstas=PLANNED, iniciales=both + counts['solo_inicial'],
                      finales=both + counts['solo_final'], ambas=both, pares=len(self.pairs))
        return counts


def match(session):
    """Alinea PH i con PH i mas 48 sin buscar sustitutos ante ausencias o vetos."""
    require(len(session.positions) == 2*GAP and 2*PLANNED == reader.COMPARISONS,
            'longitud temporal incompatible')
    strata(session.readings)
    rows = {r.i: r for r in session.readings}
    expected = {i for i, p in enumerate(session.positions, CALIBRATION)
                if not p.identity and p.value is not None}
    require(rows.keys() == expected and (session.reason is None or not rows),
            'asignaciones temporales fuera de admision')
    omitted, pairs = defaultdict(list), []
    for i, (a, b) in enumerate(zip(session.positions[:GAP], session.positions[GAP:], strict=True),
                               CALIBRATION):
        require((a.identity, a.phase, a.order) == (b.identity, b.phase, b.order),
                'plan temporal incompatible')
        if a.identity:
            continue
        x, y = rows.get(i), rows.get(i + GAP)
        if session.reason is not None:
            omitted['sin_verificar'].append(i)
        elif x is None or y is None:
            key = 'solo_inicial' if x else 'solo_final' if y else 'ninguna'
            omitted[key].append(i)
        elif x.key != y.key or x.bits != y.bits:
            # La clave contiene fase RV rb nr K CFI paridad y orden de calculo.
            omitted['incompatible'].append(i)
        else:
            pairs.append((x, y))
    plan = Schedule(tuple(pairs), {k: tuple(v) for k, v in omitted.items()})
    plan.coverage()
    return plan


@dataclass(frozen=True)
class Change:
    """El saldo se refiere solo a las dos decisiones de un mismo metodo."""
    counts: Counter
    medians: dict
    defined: Counter
    concordance: dict

    @property
    def net(self):
        """Con cero parejas el cambio no se puede medir."""
        return self.counts['finales'] - self.counts['iniciales'] if self.counts['pares'] else None

    def direction(self, field):
        """La mediana se evalua frente al saldo solo cuando el saldo tiene signo."""
        return vote(field, self.net, self.medians[field])


def measure(plan, arm):
    """Calcula la mediana de cambios pareados y el acuerdo en discordancias individuales."""
    require(arm in ARMS, 'metodo temporal desconocido')
    counts, defined = Counter(), Counter()
    changes = defaultdict(list)
    votes = {k: Counter() for k in INDICATORS}
    for x, y in plan.pairs:
        before, after = accepted(x, arm), accepted(y, arm)
        counts.update(pares=1, iniciales=int(before), finales=int(after))
        if before == after:
            counts['ambos_aciertos' if before else 'ambos_fallos'] += 1
        else:
            counts['recuperaciones' if after else 'perdidas'] += 1
        for k in INDICATORS:
            delta = difference(x.values[k], y.values[k])
            if delta is not None:
                changes[k].append(delta)
                defined[k] += 1
            if before != after:
                votes[k][vote(k, after - before, delta)] += 1
    n = counts['recuperaciones'] + counts['perdidas']
    require(sum(counts[k] for k in TRANSITIONS) == counts['pares']
            and counts['finales'] - counts['iniciales'] == counts['recuperaciones'] - counts['perdidas']
            and all(v.total() == n for v in votes.values()), 'discordancias temporales incompletas')
    return Change(counts, {k: center(changes[k]) for k in INDICATORS}, defined, votes)


def coverage(name, counts):
    """Los dos metodos se observan sobre un unico conjunto de parejas."""
    print('temporal', name, 'pares', f"{counts['pares']}/{counts['previstas']}",
          'asignaciones iniciales finales ambas', counts['iniciales'], counts['finales'], counts['ambas'],
          *(f'{k} {counts[k]}' for k in EXCLUDED))


def describe(name, arm, samples):
    """Distingue votos por pareja discordante de votos por reinicio con cambio neto."""
    counts = sum((s.counts for s in samples), Counter())
    n = counts['pares']
    net = counts['finales'] - counts['iniciales'] if n else None
    print('cambio', name, arm, 'pares', n, 'aciertos iniciales finales',
          counts['iniciales'], counts['finales'], *(f'{k} {counts[k]}' for k in TRANSITIONS),
          'saldo', fmt(net), 'discordancias', counts['recuperaciones'] + counts['perdidas'])
    if len(samples) == 1:
        print('medianas de cambios', name, arm, *(fmt(samples[0].medians[k]) for k in INDICATORS))
    else:
        signs = Counter(None if s.net is None else sign(s.net) for s in samples)
        print('reinicios por saldo', arm, 'sube igual baja sin_pares', *(signs[k] for k in (1, 0, -1, None)))
    for k in INDICATORS:
        agreements = sum((s.concordance[k] for s in samples), Counter())
        directions = Counter(s.direction(k) for s in samples)
        print('concordancia', name, arm, k, 'cambios definidos', f'{sum(s.defined[k] for s in samples)}/{n}',
              'discordancias', *(agreements[label] for label in LABELS),
              'reinicios', *(directions[label] for label in LABELS))


def report(sessions):
    """Reserva las comparaciones temporales a los reinicios principales admitidos."""
    require(len(sessions) == reader.RESETS and len({s.name for s in sessions}) == reader.RESETS,
            'faltan reinicios del plan temporal')
    print('Evolucion MIDPOINT entre mitades. PH inicial y PH inicial mas', GAP,
          'a 5.76 s nominales. Las rutas comparten las parejas.')
    print('Cambio final menos inicial. Mediana de cambios definidos en orden', *INDICATORS)
    print('Concordancia por discordancia y por reinicio en orden', *LABELS,
          'con tasa_igual para saldo nulo. Sin parejas queda indefinido.')
    totals, changes = Counter(), defaultdict(list)
    for session in sessions:
        plan = match(session)
        counts = plan.coverage()
        totals.update(counts)
        coverage(session.name, counts)
        for reason, indices in plan.omitted.items():
            print('PH inicial', session.name, reason, indices)
        for arm in ARMS:
            sample = measure(plan, arm)
            changes[arm].append(sample)
            if session.reason is None:
                describe(session.name, arm, [sample])
    coverage('ambos', totals)
    for arm in ARMS:
        describe('ambos', arm, changes[arm])
