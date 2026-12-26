# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reconstruye cada lectura de COAST y contrasta ambos inicios con los contadores Y1."""
import base64
from collections import Counter
import re
import struct
from typing import NamedTuple
import zlib

from confirmhold_host import CALIBRATION, SLOTS
from gain_wire import CAL, HEADER, PAIRS, SCALE, y1_crc
from late_host import pilot_counts
from margin_host import require
from midpoint_scope import window
from pairsib_host import RV
from quality_host import GRID_PRBS
import span_wire
from truth_metrics import ERRORS
from twin_wire import EXHAUSTED, PACKET, check_capacity, check_primary, identity, weighted as b_first

VERSIONS = (3, 131)
COPIES = len(VERSIONS) * PAIRS
ROW = struct.Struct('<10H8B')
LINE = re.compile(rb'C1 ([A-Za-z0-9+/]{96})')
END = re.compile(rb'C1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')
FIRST, IDENTITY, PREFIX, APPLIED, COMPARED, EQUAL, ERROR, UPER = (1 << bit for bit in range(8))


class Arm(NamedTuple):
    """Una ruta en orden logico, con enteros originales y RV ausente codificado como en Y1."""
    start: int
    k: int
    t01: int
    t23: int
    t11: int
    d0: int
    d1: int
    d11: int
    clip: int
    rb: int
    nr: int
    cfi: int
    rv: int
    phase: int
    mask: int
    code: int
    n0: int
    n1: int

    @property
    def grant(self):
        """Distingue la ausencia de asignacion del agotamiento tras decodificar."""
        return self.code != 0

    @property
    def accepted(self):
        """Solo las iteraciones uno a ocho representan una aceptacion estricta."""
        return 0 < self.code < EXHAUSTED

    @property
    def geometry(self):
        """La igualdad de geometria incluye el tamano de bloque y el calendario."""
        return self.rb, self.nr, self.cfi, self.k, self.phase, self.rv, self.n0, self.n1


class Observation(NamedTuple):
    """Conserva ambas rutas aun cuando falte una asignacion o las dos."""
    i: int
    a: Arm
    b: Arm
    flags: int
    arena: bool
    lock: bool
    previous: int | None

    @property
    def identity(self):
        return bool(self.flags & IDENTITY)

    @property
    def b_first(self):
        return bool(self.flags & FIRST)

    @property
    def applied(self):
        return bool(self.flags & APPLIED)

    @property
    def changed(self):
        """La conservacion de una correccion nula no cambia el inicio."""
        return self.a.start != self.b.start

    @property
    def same_geometry(self):
        """Solo estas parejas pueden entrar en los contrastes de calidad."""
        return self.a.grant and self.b.grant and self.a.geometry == self.b.geometry

    @property
    def outcome(self):
        """El calendario cuenta cada ausencia como cero aciertos en su propia ruta."""
        return f'{int(self.a.accepted)}{int(self.b.accepted)}'


def consume(row, line):
    """Mantiene el cierre aun con errores declarados para conservar el diagnostico."""
    saved, y1 = row['coast'], row['transport']
    require(not y1['packets'] and not y1['damaged'] and y1['count'] is None,
            'C1 tras el inicio de Y1')
    require(saved['count'] is None, 'C1 tras el cierre')
    if line.lstrip().startswith(b'C1END'):
        match = END.fullmatch(line)
        require(match is not None, 'formato C1END incorrecto')
        saved.update(count=int(match[1]), err=int(match[2]))
    else:
        match = LINE.fullmatch(line)
        require(match is not None and len(saved['packets']) < COPIES, 'formato o cantidad C1 incorrecta')
        saved['packets'].append(match[1].decode('ascii'))


def packets(row, *, diagnostic=False):
    """Exige igualdad de ambas copias y sus enlaces a las dos rondas Y1 sin reparar huecos."""
    saved = row['coast']
    require(isinstance(saved, dict) and set(saved) == {'packets', 'count', 'err'}
            and type(saved['count']) is int and saved['count'] == PAIRS
            and type(saved['err']) is int and saved['err'] >= 0
            and (diagnostic or not saved['err']), 'cierre C1END incompleto o con error')
    texts = saved['packets']
    require(isinstance(texts, list) and len(texts) == COPIES, 'rondas C1 incompletas')
    require(type(row['mode']) is int and row['mode'] in (2, 3)
            and type(row['inv']) is int and row['inv'] in (0, 1), 'modo o inversion C1 invalido')
    y1 = row['transport']['packets']
    require(isinstance(y1, list) and len(y1) == 2*SLOTS, 'rondas Y1 incompletas para C1')
    first = []
    for pos, text in enumerate(texts):
        turn, j = divmod(pos, PAIRS)
        require(type(text) is str and text.isascii() and len(text) == 96, 'texto C1 invalido')
        raw = base64.b64decode(text, validate=True)
        require(len(raw) == PACKET.size and base64.b64encode(raw).decode('ascii') == text,
                'base64 C1 no canonico')
        require(zlib.crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little'), f'CRC C1 incorrecto en {j}')
        version, index, mode, inv, link = HEADER.unpack_from(raw)
        require((version, index, mode, inv) == (VERSIONS[turn], j, row['mode'], row['inv']),
                f'orden, version, modo o inversion C1 incorrecto en {j}')
        if turn:
            require(raw[1:-4] == first[j][1:-4], f'copias C1 distintas en {j}')
        else:
            require(link == y1_crc(y1, j), f'enlace C1 a Y1 incorrecto en {j}')
            first.append(raw)
    return first


def components(rb, nr, cfi):
    """Cuenta componentes de SF5 de cada mitad descontando la reserva central y los pilotos."""
    dc = GRID_PRBS // 2
    center = max(0, min(rb + nr, dc + 3) - max(rb, dc - 3))
    first = ((7-cfi)*12 - 4 - 4*(cfi == 1))*nr - 24*center
    return 2*first, 2*(7*12 - 3*4)*nr


def check_arm(x, phase, i, arm):
    """Contrasta geometria y estado de cada ruta sin deducir una asignacion por la mascara."""
    where = f'{arm} en PH{i}'
    require(0 <= x.start <= 364, 'inicio fuera del banco ' + where)
    require(0 <= x.code <= EXHAUSTED, 'estado tecnico o reservado ' + where)
    require(0 <= x.mask < 8, 'mascara SF6 o bit reservado SF5 ' + where)
    require(x.phase == phase and x.rv == (RV[phase] if x.grant else -1), 'fase o RV ' + where)
    metrics = x.t01, x.t23, x.t11, x.d0, x.d1, x.d11
    if not x.grant:
        require(not any((*metrics, x.clip, x.k, x.rb, x.nr, x.cfi, x.n0, x.n1)),
                'datos sin asignacion ' + where)
        return
    require(1 <= x.cfi <= 3 and x.mask == 1 << (x.cfi-1), 'mascara incompatible con CFI ' + where)
    bits, _ = check_capacity(x._asdict(), i)
    require(all(pilot_counts(x.rb, x.nr)) and 0 < x.n0 and 0 < x.n1, 'pilotos o mitades ' + where)
    require(all(0 <= v <= SCALE for v in metrics) and 0 <= x.clip <= bits,
            'metricas o recortes W ' + where)


def observation(row, i, raw, state, arena, previous):
    """Reproduce el plan causal solo con detecciones anteriores de este reinicio."""
    j, h = divmod(i-CALIBRATION, 2)
    ph, q, s, z = (row[k][i] for k in ('ph', 'qual', 'smt', 'span'))
    w = window(ph)
    require(not w.issues and w.i == i, f'geometria A en PH{i}')
    start, k, t01, t23, t11, d0, d1, d11, ca, cb, rb, nr, cfi, rv, phase, ma, mb, flags = ROW.unpack(raw)
    apply = not w.lock and previous is not None and not identity(j)
    expected = w.nominal + previous if apply else w.start
    require(not flags & ERROR, f'error tecnico C1 en PH{i}')
    require(bool(flags & FIRST) == b_first(j, row['inv'], h)
            and bool(flags & IDENTITY) == identity(j), f'orden o identidad programada en PH{i}')
    require(bool(flags & APPLIED) == apply and start == expected, f'conservacion o inicio B en PH{i}')
    ac, bc = state & 15, state >> 4
    check_primary(row, i, ac)
    # Las mediciones activas de A corresponden a SMT y a la rama aplicada de SPAN.
    a = Arm(w.start, q['k'], s['t01'], z['t23b'], z['t11b'], s['d0'], s['d1'], z['d11b'],
            ca, q['rb'], q['nr'], q['cfi'], ph['rv'], ph['phase'], ma, ac, q['n0'], q['n1'])
    b = Arm(start, k, t01, t23, t11, d0, d1, d11, cb, rb, nr, cfi, -1 if rv == 255 else rv,
            phase, mb, bc, *components(rb, nr, cfi))
    planned = 2*(row['mode']-2) + 4*h
    check_arm(a, planned, i, 'A')
    check_arm(b, planned, i, 'B')
    require(bool(flags & PREFIX) == bool(flags & UPER) == b.accepted, f'prefijo o UPER B en PH{i}')
    require(not arena or a.grant or b.grant, f'reserva sin asignacion en PH{i}')
    if a.start == b.start:
        require(a == b, f'inicios iguales con mediciones o decisiones distintas en PH{i}')
    compare = (a.start == b.start and a.grant) or (a.accepted and b.accepted)
    require(bool(flags & COMPARED) == bool(flags & EQUAL) == compare
            and (not compare or a.k == b.k), f'comparacion de bytes C1 en PH{i}')
    return Observation(i, a, b, flags, arena, bool(w.lock), previous)


def audit_primary(row, values, clips, codes):
    """Exige que los acumulados GAP y MASK solo cuenten la ruta A y la calibracion."""
    gap, mask = row['gap'], row['mask']
    expected = Counter()
    remaining = Counter({v: mask[f'm0_{v}'] for v in range(16)})
    require(not any(remaining[v] for v in range(8, 16)), 'bit reservado SF5 en MASK')
    for i, p in enumerate(row['ph']):
        q, s = row['qual'][i], row['smt'][i]
        if i < CALIBRATION:
            code, clip = codes[i], clips[i]
            check_primary(row, i, code)
            if code:
                check_capacity(q, i)
                remaining[1 << (q['cfi']-1)] -= 1
        else:
            a = values[i-CALIBRATION].a
            code, clip = a.code, a.clip
            remaining[a.mask] -= 1
        bits, zero = q['n0'] + q['n1'], s['zero']
        require(0 <= zero <= bits and 0 <= clip <= bits-zero and (code or not clip),
                f'ceros o recortes W incompatibles en PH{i}')
        if not code:
            continue
        hit = code < EXHAUSTED
        side = 'a' if hit else 'x'
        expected['g'] += 1
        expected[f'i{code}' if hit else 'x'] += 1
        if hit:
            expected['ub' if code <= 4 else 'ur'] += 1
        if clip:
            expected['cx' if not hit else 'cb' if code <= 4 else 'cr'] += 1
        for suffix, count in (('e', bits), ('p', bits), ('z', zero), ('c', clip)):
            expected[side+suffix] += count
    # C1 omite las mascaras de calibracion. Las asignadas si se conocen por CFI.
    require(min(remaining.values()) >= 0 and sum(remaining.values()) == codes.count(0),
            'mascaras A incompatibles con MASK')
    for key in ('g', 'x', 'ub', 'ur', 'cb', 'cr', 'cx', *(f'i{k}' for k in range(1, 9)),
                *(side+k for side in 'ax' for k in 'epzc')):
        require(gap[key] == expected[key], f'GAP incompatible con C1 en {key}')


def unpack(row):
    """Verifica el transporte y devuelve las 96 posiciones, sin propagar la calibracion."""
    try:
        stats = span_wire.audit_transport(row, SLOTS)
        require(stats['y1_packets'] == 2*SLOTS and not stats['y1_missing']
                and not stats['y1_damaged'], 'rondas Y1 incompletas para C1')
        values, calibration, codes = [], bytearray(), []
        previous, arena = None, None
        for j, raw in enumerate(packets(row)):
            _, a, b, clip, first, second, extra, _ = PACKET.unpack(raw)
            require(extra < 64, f'bits reservados en C1 {j}')
            if j < CAL.size:
                calibration.append(clip)
            else:
                require(clip == 0, f'byte de calibracion reservado en C1 {j}')
            if j < CAL.size and not j % 2:
                codes.append(extra & 15)
            else:
                require(not extra & 15, f'estado de calibracion reservado en C1 {j}')
            for h, (data, state) in enumerate(((a, first), (b, second))):
                i = CALIBRATION + 2*j + h
                x = observation(row, i, data, state, bool(extra & (16 << h)), previous)
                if x.a.grant or x.b.grant:
                    # La calibracion controla el origen en placa. C1 lo expone desde PH8.
                    require(arena is None or arena == x.arena, f'cambio de reserva en PH{i}')
                    arena = x.arena
                if row['ph'][i]['lock']:
                    previous = row['ph'][i]['cp']
                values.append(x)
        audit_primary(row, values, CAL.unpack(calibration), codes)
        return tuple(values)
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro C1 no verificable') from exc


admitted = unpack
