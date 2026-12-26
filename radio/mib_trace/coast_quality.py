# SPDX-License-Identifier: AGPL-3.0-or-later
"""Calidad de pilotos y dispersion en las dos lecturas de cada posicion COAST."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys
from typing import NamedTuple

import coast_metrics as reader
import coast_wire as wire
from confirmhold_metrics import result
from gain_quality import MISSING, center, fmt, sign
from margin_host import require
from truth_metrics import ERRORS


FIELDS = ('T01', 'T23', 'T11', 'D0', 'D1', 'D11', 'L', 'clip')
AGES = ('1', '2-3', '4-7', '8+')
QUARTER = (reader.SLOTS - reader.CALIBRATION) // 4


class Reading(NamedTuple):
    """Conserva el indice aunque falten las mediciones o se vete el reinicio."""
    i: int
    position: reader.Position
    parity: int | None
    age: int | None
    a: dict | None
    b: dict | None
    delta: dict | None

    @property
    def observation(self):
        return self.position.value

    @property
    def key(self):
        """La clave para cruzar aciertos y fallos solo existe con geometria comun."""
        require(self.delta is not None, 'lectura sin geometria comun')
        x = self.observation.a
        return x.phase, x.rv, x.rb, x.nr, x.k, x.cfi, x.n0, x.n1, self.parity, self.position.order


class Session(NamedTuple):
    """Separa las identidades programadas de las comparaciones y conserva el calendario."""
    name: str
    mode: int
    inv: int
    reason: str | None
    slots: tuple

    @property
    def positions(self):
        return tuple(r.position for r in self.slots)

    @property
    def readings(self):
        return tuple(r for r in self.slots if not r.position.identity and r.delta is not None)

    @property
    def controls(self):
        return tuple(r for r in self.slots if r.position.identity and r.delta is not None)


def measure(arm):
    """D11 ya forma parte de D1. Las dos mitades pesan por sus componentes reales."""
    require(arm.grant and arm.n0 > 0 and arm.n1 > 0, 'calidad sin componentes')
    lower = Fraction(arm.n0*arm.d0 + arm.n1*arm.d1, arm.n0 + arm.n1)
    values = arm.t01, arm.t23, arm.t11, arm.d0, arm.d1, arm.d11, lower, arm.clip
    return dict(zip(FIELDS, values, strict=True))


def analyze(name, index, row, reason=None):
    """Usa el veto del lector conjunto y solo actualiza el antecedente tras cada posicion."""
    require(name in reader.OUTPUTS and type(index) is int and 0 <= index < len(reader.OUTPUTS[name]),
            'reinicio fuera del plan COAST')
    mode, inv = int(reader.OUTPUTS[name][index]), int(reader.INVERSIONS[name][index])
    if reason is None:
        require(isinstance(row, dict) and row.get('status') == 'complete'
                and (row['mode'], row['inv'], row['index']) == (mode, inv, index+1),
                'reinicio COAST incompleto o fuera de orden')
    positions = reader.positions(name, index, row, reason)
    slots, last = [], None
    for i, p in enumerate(positions, reader.CALIBRATION):
        x = p.value
        parity = age = a = b = delta = None
        if x is not None:
            require(x.i == i and (last is None) == (x.previous is None),
                    f'antecedente COAST incompatible en PH{i}')
            parity = row['span'][i]['parity']
            age = None if last is None else i-last
            if x.same_geometry:
                a, b = measure(x.a), measure(x.b)
                delta = {k: b[k]-a[k] for k in FIELDS}
                require(x.changed or not any(delta.values()), f'calidad distinta a igual inicio en PH{i}')
            # Tambien cuentan las detecciones sin asignacion y las de una identidad.
            if x.lock:
                last = i
        slots.append(Reading(i, p, parity, age, a, b, delta))
    session = Session(f'{Path(name).stem}/S{index+1}', mode, inv, reason, tuple(slots))
    n = reader.tally(positions)
    require(n['previstas'] == reader.COMPARISONS and n['id_previstas'] == reader.IDENTITIES
            and n['calidad'] == len(session.readings) and n['id_calidad'] == len(session.controls)
            and n['verificadas'] + n['id_verificadas'] == (len(slots) if reason is None else 0),
            'denominadores de calidad COAST incompatibles')
    return session


@reader.host.scope()
def load(paths):
    """Exige el control por separado o la auditoria conjunta desde la misma carpeta."""
    paths = tuple(map(Path, paths))
    names = tuple(p.name for p in paths)
    technical = names == (reader.CONTROL,)
    require(technical or (names == reader.SERIES and paths[0].resolve() == paths[1].with_name(names[0]).resolve()),
            'se requiere el control solo o ambos bloques COAST en orden y en la misma carpeta')
    if technical:
        inputs = (reader.read_series(paths[0]),)
        intact = not inputs[0][1]
    else:
        inputs, intact = reader.evaluate(paths[-1])
    blocks = []
    for name, (data, invalid) in zip(names, inputs, strict=True):
        order, rows = reader.OUTPUTS[name], data['sessions']
        require(data['order'] == order and set(invalid) <= set(range(len(order))),
                'orden o indices de exclusion incompatibles')
        print('archivo', name, 'imagen', data['sha256'])
        blocks.append(tuple(analyze(name, i, rows[i] if i < len(rows) else None, invalid.get(i))
                            for i in range(len(order))))
    require(intact == all(s.reason is None for block in blocks for s in block),
            'integridad COAST contradictoria')
    return technical, blocks, intact


class Change(NamedTuple):
    """Las ternas indican el signo numerico de B menos A sin invertir la dispersion."""
    a: Fraction | None
    b: Fraction | None
    delta: Fraction | None
    signs: tuple


def summarize(rows):
    """Calcula la mediana de las diferencias individuales sin restar medianas marginales."""
    rows = tuple(rows)
    require(all(r.delta is not None for r in rows), 'calidad sin doble asignacion de igual geometria')
    changes = {}
    for k in FIELDS:
        values = [r.delta[k] for r in rows]
        counts = Counter(map(sign, values))
        changes[k] = Change(center(r.a[k] for r in rows), center(r.b[k] for r in rows),
                            center(values), tuple(counts[d] for d in (1, 0, -1)))
    return changes


def quality(label, group, slots):
    """El denominador previo al filtro incluye agotamientos y ausencias verificadas."""
    rows = [r for r in slots if r.delta is not None]
    prefix = ('calidad', label, group, 'pares', f'{len(rows)}/{len(slots)}')
    if not rows:
        print(*prefix, MISSING)
        return
    changes = summarize(rows)
    # Los componentes de A y B coinciden en cada pareja, incluso si varian entre parejas.
    bits = sum(r.observation.a.n0+r.observation.a.n1 for r in rows)
    print(*prefix, 'medianas A', *(fmt(v.a) for v in changes.values()),
          'B', *(fmt(v.b) for v in changes.values()), 'B-A', *(fmt(v.delta) for v in changes.values()),
          'signos', *('/'.join(map(str, v.signs)) for v in changes.values()),
          'recortes A B componentes', sum(r.a['clip'] for r in rows), sum(r.b['clip'] for r in rows), bits)


def calendar(label, slots):
    """Cuenta el calendario antes de filtrar por presencia, resultado o geometria."""
    n = reader.tally(r.position for r in slots)
    print('calendario', label, 'verificadas', f"{n['verificadas']}/{n['previstas']}",
          'excluidas', n['excluida'], 'sin verificar', n['sin_verificar'],
          *(f'{k} {n[k]}' for k in reader.CLASSES), 'saldo', n['saldo'] if n['verificadas'] else MISSING,
          *(f'{k} {n[k]}' for k in ('ambas', 'solo_A', 'solo_B', 'ninguna', 'distinta', 'calidad')))
    if n['id_previstas']:
        print('identidades', label, 'verificadas', f"{n['id_verificadas']}/{n['id_previstas']}",
              'aciertos', n['id_A'], 'agotamientos', n['id_agotada_A'], 'ausentes', n['id_ninguna'],
              'calidad', n['id_calidad'], 'excluidas', n['id_excluida'], 'sin verificar', n['id_sin_verificar'])
    return n


def decisions(label, slots):
    """Las cuatro decisiones conservan el orden A y B incluso cuando B se ejecuto primero."""
    quality(label, 'todas', slots)
    for key in reader.CLASSES:
        quality(label, key, [r for r in slots if r.observation.outcome == key])
    for arm in ('A', 'B'):
        for accepted, status in ((True, 'acierto'), (False, 'fallo')):
            # Una ausencia no equivale a un fallo de decodificacion de esa ruta.
            group = [r for r in slots if (x := getattr(r.observation, arm.lower())).grant
                     and x.accepted == accepted]
            quality(label, f'{arm}_{status}', group)


def age_group(age):
    """Los limites provienen del protocolo y se miden en intervalos desde la deteccion."""
    require(age is not None and age > 0, 'cambio sin antecedente')
    return AGES[sum(age >= boundary for boundary in (2, 4, 8))]


def describe(label, sessions, technical):
    """Una identidad programada y un inicio igual natural tienen denominadores separados."""
    slots = [r for s in sessions for r in s.slots]
    n = calendar(label, slots)
    verified = [r for r in slots if r.observation is not None]
    ids = [r for r in verified if r.position.identity]
    pairs = [r for r in verified if not r.position.identity]
    changed = [r for r in pairs if r.observation.changed]
    same = [r for r in pairs if not r.observation.changed]
    require(len(changed) == n['cambiadas'] and len(same) == n['detectadas']+n['sin_antecedente']+n['delta_cero']
            and len(ids) == n['id_verificadas'], 'plan de cambios COAST incompleto')
    print('inicios', label, 'cambios', len(changed), 'iguales naturales', len(same),
          'deteccion', n['detectadas'], 'sin antecedente', n['sin_antecedente'], 'delta cero', n['delta_cero'])
    if not verified:
        print('calidad', label, MISSING)
        return
    decisions(label, pairs)
    quality(label, 'identidades', ids)
    quality(label, 'iguales', same)
    quality(label, 'deteccion', [r for r in same if r.observation.lock])
    quality(label, 'sin_antecedente', [r for r in same if r.age is None and not r.observation.lock])
    quality(label, 'delta_cero', [r for r in same if r.observation.applied])
    calendar(label+'/cambios', changed)
    decisions(label+'/cambios', changed)
    if technical:
        return
    for age in AGES:
        quality(label, 'cambios/edad_'+age, [r for r in changed if age_group(r.age) == age])
    for direction, name in ((1, 'positivo'), (-1, 'negativo')):
        quality(label, 'cambios/'+name, [r for r in changed if sign(r.observation.previous) == direction])
    for order in reader.ORDERS:
        quality(label, 'cambios/'+order, [r for r in changed if r.position.order == order])
    for parity in (0, 1):
        quality(label, f'cambios/paridad_{parity}', [r for r in changed if r.parity == parity])
    # La fase y el cuarto siguen el calendario, sin compactar los huecos ni los controles.
    for phase in sorted({r.position.phase for r in pairs}):
        quality(label, f'cambios/F{phase}/RV{wire.RV[phase]}', [r for r in changed if r.position.phase == phase])
    for first in range(reader.CALIBRATION, reader.SLOTS, QUARTER):
        end = first + QUARTER
        quality(label, f'cambios/PH{first}-{end-1}', [r for r in changed if first <= r.i < end])


def report(paths):
    """Los vetos impiden el PASS y mantienen la descripcion de los reinicios admitidos."""
    technical, blocks, intact = load(paths)
    print('COAST control tecnico fuera del contraste' if technical else 'COAST diagnostico descriptivo')
    print('Medianas y signos positivo/igual/negativo de B-A en orden', *FIELDS)
    print('T D L en unidades de 0.0001. L pondera por componentes. Dispersion antes del peso W, distinta de EVM.')
    print('Pares de igual geometria sobre posiciones verificadas del grupo. Recortes W por ruta.')
    print('Fallo por ruta indica agotamiento. En el calendario una ausencia aporta cero aciertos.')
    print('Fase del calendario y RV solo si hay asignacion. Cuartos por indice PH original.')
    names = (reader.CONTROL,) if technical else reader.SERIES
    for name, block in zip(names, blocks, strict=True):
        for s in block:
            print('reinicio', s.name, 'modo', s.mode, 'inv', s.inv)
            if s.reason is not None:
                print('excluido', s.name, s.reason)
            describe(s.name, [s], technical)
        describe(Path(name).stem, block, technical)
    if technical:
        print('Control tecnico COAST', result(intact), 'sin dictamen de asociacion')
        return intact
    sessions = [s for block in blocks for s in block]
    for mode in reader.MODES:
        describe(f'modo{mode}', [s for s in sessions if s.mode == mode], False)
    describe('ambos', sessions, False)
    valid = sum(s.reason is None for s in sessions)
    print('Integridad para calidad COAST', result(intact), f'{valid}/{len(sessions)}')
    print('Asociacion descriptiva con lecturas dependientes. Sin dictamen de continuidad ni seleccion.')
    return intact


def self_test():
    """Usa exclusivamente sesiones sinteticas con almacenamiento en memoria."""
    import unittest
    import coast_quality_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(coast_quality_test)
    require(suite.countTestCases() > 0, 'sin pruebas de calidad COAST')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


def main(args):
    """La salida refleja la integridad del control o de ambos bloques sin votar por una ruta."""
    if len(args) not in (1, 2):
        print('coast_quality.py --self-test |', reader.CONTROL, '|', *reader.SERIES, file=sys.stderr)
        return 2
    try:
        ok = self_test() if args == ['--self-test'] else report(args)
        return 0 if ok else 2
    except (OSError, *ERRORS) as exc:
        print('Diagnostico COAST no verificable.',
              exc if isinstance(exc, ValueError) else 'Revisar los registros locales.')
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
