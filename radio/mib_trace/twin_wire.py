# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba T1 por posicion contra las dos rondas Y1 y los acumulados primarios."""
import base64
from collections import Counter
import math
import re
import struct
from typing import NamedTuple
import zlib

from confirmhold_host import CALIBRATION, SLOTS
from gain_wire import (APPLIED, CAL, DEFINED, ERROR, HEADER, NULL_GAIN, PAIRS, PLAN, PRESENT,
                       ROW, SCALE, TAIL_PLUS, TAIL_U, TAIL_W, audit_gap, geometry, y1_crc)
from margin_host import require
import span_wire
from truth_metrics import ERRORS

VERSIONS = (2, 130)
COPIES = len(VERSIONS) * PAIRS
PACKET = struct.Struct('<8s28s28s4BI')
LINE = re.compile(rb'T1 ([A-Za-z0-9+/]{96})')
END = re.compile(rb'T1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')
PREFIX, SECOND_PREFIX, SECOND_UPER, ARENA, COMPARED, EQUAL, IDENTITY = (
    1 << bit for bit in range(9, 16))
# Los tamanos del turbo hasta la capacidad de 128 bytes cambian de paso tras K 512.
SIZES = frozenset(range(40, 513, 8)) | frozenset(range(528, 1025, 16))
CAPACITY = 3168
EXHAUSTED = 9


class Observation(NamedTuple):
    """Misma cuantizacion que GAIN con resultados separados de las dos pasadas."""
    flags: int
    zero_u: int
    clip_u: int
    zero_w: int
    clip_w: int
    z_plus: int
    c: int
    p11b: int
    initial: float
    final: float
    r: float | None
    primary: int
    secondary: int
    same_input: bool

    @property
    def z_minus(self):
        """Componentes nulas con U que dejaron de serlo con W."""
        return self.z_plus + self.zero_u - self.zero_w

    @property
    def weighted(self):
        """La primaria fue W incluso en una repeticion de W."""
        return bool(self.flags & APPLIED)

    @property
    def arena(self):
        """El sello temporal corresponde a ambas pasadas de esta observacion."""
        return bool(self.flags & ARENA)

    @property
    def identity(self):
        """Una repeticion no cuenta como voto entre metodos."""
        return bool(self.flags & IDENTITY)

    @property
    def u(self):
        """Una identidad W no midio una decision de U."""
        if self.identity and self.weighted:
            return None
        return (self.secondary if self.weighted else self.primary) < EXHAUSTED

    @property
    def w(self):
        """Una identidad U no midio una decision de W."""
        if self.identity and not self.weighted:
            return None
        return (self.primary if self.weighted else self.secondary) < EXHAUSTED

    @property
    def outcome(self):
        """Expresa la aceptacion en orden U W independientemente del orden de calculo."""
        return None if self.identity else f'{int(self.u)}{int(self.w)}'


def weighted(j, inv, h):
    """Orden de la primera decision segun grupo, inversion y mitad."""
    return bool((j % 4 in (1, 2)) ^ inv ^ h)


def identity(j):
    """Las dos posiciones del grupo reservado repiten su propio metodo primario."""
    return j % 6 == 0


def consume(row, line):
    """Conserva los cierres con errores para poder distinguirlos de un CRC agotado."""
    saved, y1 = row['twin'], row['transport']
    require(not y1['packets'] and not y1['damaged'] and y1['count'] is None,
            'T1 tras el inicio de Y1')
    require(saved['count'] is None, 'T1 tras el cierre')
    if line.lstrip().startswith(b'T1END'):
        match = END.fullmatch(line)
        require(match is not None, 'formato T1END incorrecto')
        saved.update(count=int(match[1]), err=int(match[2]))
    else:
        match = LINE.fullmatch(line)
        require(match is not None and len(saved['packets']) < COPIES,
                'formato o cantidad T1 incorrecta')
        saved['packets'].append(match[1].decode('ascii'))


def check_capacity(q, i):
    """Valida K y E antes de usar las cotas de los acumuladores, tambien al calibrar."""
    k = q['k']
    bits, n = geometry(q, i)
    require(k in SIZES and 0 < bits == q['n0'] + q['n1'], f'K o E invalido en PH{i}')
    length = 3 * (k + 4)
    ncb = 3 * 32 * ((k + 4 + 31) // 32)
    turns = (bits + length - 1) // length
    require(length + 16 <= CAPACITY and ncb <= CAPACITY and turns*127 < 10000,
            f'capacidad o centinela T1 en PH{i}')
    return bits, n


def check_quality(row, i, x, raw):
    """Conserva las cotas GAIN sobre las dos cuantizaciones de los mismos simbolos."""
    bits, n = check_capacity(row['qual'][i], i)
    tail = 4*n
    span = row['span'][i]
    require(16*span['tail16'] == tail, f'cola T1 incompatible en PH{i}')
    require(x.zero_u + x.clip_u <= bits and x.zero_w + x.clip_w <= bits,
            f'ceros y recortes T1 en PH{i}')
    require(0 <= x.z_plus <= min(x.zero_w, bits-x.zero_u)
            and 0 <= x.z_minus <= min(x.zero_u, bits-x.zero_w), f'transiciones T1 en PH{i}')
    for flag, count in ((TAIL_U, x.clip_u), (TAIL_W, x.clip_w), (TAIL_PLUS, x.z_plus)):
        require(count > 0 if x.flags & flag else count <= bits-tail,
                f'indicador de cola T1 {flag} en PH{i}')
    outside = (0 if x.flags & TAIL_W else x.clip_w) + (0 if x.flags & TAIL_PLUS else x.z_plus)
    require(outside <= bits-tail, f'capacidad T1 fuera de cola en PH{i}')
    require(abs(x.p11b) <= min(SCALE, span['t11b']+1), f'proyeccion P11B en PH{i}')
    require(all(math.isfinite(v) and v > 0 for v in (x.initial, x.final)),
            f'potencia T1 en PH{i}')
    # Medio paso mas cinco centesimas de tolerancia por la representacion float32.
    nonzero = n - int(bool(x.flags & NULL_GAIN))
    require((20*x.c+11)*n >= 20*SCALE and (20*x.c-11)*n <= 20*SCALE*nonzero,
            f'concentracion C en PH{i}')
    if x.flags & DEFINED:
        require(not raw[-1] & 128 and math.isfinite(x.r) and 0 <= x.r <= n,
                f'relacion R en PH{i}')
        return x
    require(raw[-4:] == bytes(4), f'R sin definir con bytes no nulos en PH{i}')
    return x._replace(r=None)


def check_primary(row, i, code):
    """El agotamiento solo es valido con asignacion y sin aceptacion de ningun tipo."""
    p, join = row['ph'][i], row['join'][i]
    require(p['grant'] == join['trust'] in (0, 1) and not p['veto'],
            f'asignacion o veto T1 en PH{i}')
    require(1 <= code <= EXHAUSTED if p['grant'] else code == 0, f'estado primario en PH{i}')
    require(p['crc'] == p['uper'] == join['accepted'] == (0 < code < EXHAUSTED),
            f'estado primario y aceptacion incompatibles en PH{i}')


def observation(row, i, raw, codes, same_input):
    """Comprueba el plan aun sin asignacion y exige identidad hasta la salida cuando procede."""
    j, h = divmod(i-CALIBRATION, 2)
    planned = weighted(j, row['inv'], h)
    a, b = codes & 15, codes >> 4
    check_primary(row, i, a)
    if not row['ph'][i]['grant']:
        require(not b and not same_input and raw == bytes([int(planned)]) + bytes(ROW.size-1),
                f'T1 sin asignacion o plan incorrecto en PH{i}')
        return None
    x = Observation(*ROW.unpack(raw), a, b, same_input)
    require(1 <= b <= EXHAUSTED, f'estado secundario en PH{i}')
    expected = PRESENT | (PLAN | APPLIED if planned else 0)
    require(x.flags & (PLAN | PRESENT | APPLIED | ERROR) == expected,
            f'plan, presencia o error T1 en PH{i}')
    require(x.identity == identity(j) and (not x.identity or same_input),
            f'control de identidad T1 incorrecto en PH{i}')
    first, second = a < EXHAUSTED, b < EXHAUSTED
    require(bool(x.flags & PREFIX) == first
            and bool(x.flags & SECOND_PREFIX) == bool(x.flags & SECOND_UPER) == second,
            f'CRC prefijo o UPER T1 en PH{i}')
    require(not same_input or a == b, f'iteraciones distintas con entrada identica en PH{i}')
    comparison = same_input or (first and second)
    require(bool(x.flags & COMPARED) == bool(x.flags & EQUAL) == comparison,
            f'comparacion de bytes T1 en PH{i}')
    return check_quality(row, i, x, raw)


def audit_primary(row, values, clips, codes):
    """Reconstruye GAP por iteracion y clase de recorte con las ocho calibraciones incluidas."""
    audit_gap(row, values, clips)
    totals = Counter()
    for i, p in enumerate(row['ph']):
        if i < CALIBRATION:
            code, clip = codes[i], clips[i]
            check_primary(row, i, code)
            if p['grant']:
                check_capacity(row['qual'][i], i)
        elif p['grant']:
            x = values[i-CALIBRATION]
            code, clip = x.primary, x.clip_w if x.weighted else x.clip_u
        else:
            continue
        if not code:
            continue
        totals['g'] += 1
        totals['x' if code == EXHAUSTED else f'i{code}'] += 1
        if code <= 8:
            totals['ub' if code <= 4 else 'ur'] += 1
        if clip:
            totals['cx' if code == EXHAUSTED else 'cb' if code <= 4 else 'cr'] += 1
    for key in ('g', 'x', 'cb', 'cr', 'cx', 'ub', 'ur', *(f'i{k}' for k in range(1, 9))):
        require(row['gap'][key] == totals[key], f'GAP incompatible con T1 en {key}')


def packets(row, *, diagnostic=False):
    """Exige dos cuerpos identicos salvo version y CRC antes de interpretar los datos."""
    saved = row['twin']
    require(isinstance(saved, dict) and set(saved) == {'packets', 'count', 'err'}
            and type(saved['count']) is int and saved['count'] == PAIRS
            and type(saved['err']) is int and saved['err'] >= 0
            and (diagnostic or not saved['err']), 'cierre T1END incompleto o con error')
    texts = saved['packets']
    require(isinstance(texts, list) and len(texts) == COPIES, 'rondas T1 incompletas')
    require(type(row['mode']) is int and row['mode'] in (2, 3)
            and type(row['inv']) is int and row['inv'] in (0, 1), 'modo o inversion T1 invalido')
    y1 = row['transport']['packets']
    require(isinstance(y1, list) and len(y1) == 2*SLOTS, 'rondas Y1 incompletas para T1')
    first = []
    for pos, text in enumerate(texts):
        turn, j = divmod(pos, PAIRS)
        require(type(text) is str and text.isascii() and len(text) == 96, 'texto T1 invalido')
        raw = base64.b64decode(text, validate=True)
        require(len(raw) == PACKET.size and base64.b64encode(raw).decode('ascii') == text,
                'base64 T1 no canonico')
        require(zlib.crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little'), f'CRC T1 incorrecto en {j}')
        version, index, mode, inv, link = HEADER.unpack_from(raw)
        require((version, index, mode, inv) == (VERSIONS[turn], j, row['mode'], row['inv']),
                f'orden, version, modo o inversion T1 incorrecto en {j}')
        if turn:
            require(raw[1:-4] == first[j][1:-4], f'copias T1 distintas en {j}')
        else:
            require(link == y1_crc(y1, j), f'enlace T1 a Y1 incorrecto en {j}')
            first.append(raw)
    return first


def diagnostic(row):
    """Desglosa un veto con ambas rondas intactas sin emitir decisiones de radio."""
    stats = span_wire.audit_transport(row, SLOTS)
    require(stats['y1_packets'] == 2*SLOTS and not stats['y1_damaged']
            and not stats['y1_missing'], 'diagnostico sin Y1 completo')
    reasons = {}
    for j, raw in enumerate(packets(row, diagnostic=True)):
        _, a, b, _, first, second, extra, _ = PACKET.unpack(raw)
        if j < CAL.size and not j % 2:
            i = j//2
            try:
                check_primary(row, i, extra & 15)
            except ValueError:
                reasons[i] = 'tecnico'
        for h, (data, state) in enumerate(((a, first), (b, second))):
            i = CALIBRATION + 2*j + h
            p = row['ph'][i]
            if p['veto'] or p['grant'] != row['join'][i]['trust']:
                reasons[i] = 'veto'
                continue
            try:
                value = observation(row, i, data, state, bool(extra & (16 << h)))
            except ValueError:
                reasons[i] = 'tecnico'
            else:
                reasons[i] = 'ausente' if value is None else 'excluida'
    return reasons


def unpack(row):
    """Devuelve las 96 posiciones sin convertir las ausencias en resultados negativos."""
    values, calibration, codes = [], bytearray(), []
    own = False
    for j, raw in enumerate(packets(row)):
        _, a, b, clip, first, second, extra, _ = PACKET.unpack(raw)
        require(extra < 64, f'bits reservados en T1 {j}')
        if j < CAL.size:
            calibration.append(clip)
        else:
            require(clip == 0, f'byte de calibracion T1 reservado en {j}')
        if j < CAL.size and not j % 2:
            codes.append(extra & 15)
        else:
            require(not extra & 15, f'estado de calibracion reservado en {j}')
        for h, (data, state) in enumerate(((a, first), (b, second))):
            i = CALIBRATION + 2*j + h
            x = observation(row, i, data, state, bool(extra & (16 << h)))
            if x is not None:
                # La reserva propia de SOLOARENA persiste incluso si faltan asignaciones.
                require(not own or not x.arena, f'paso de reserva propia a temporal en PH{i}')
                own = not x.arena
            values.append(x)
    audit_primary(row, values, CAL.unpack(calibration), codes)
    return tuple(values)


def admitted(row):
    """Permite comprobar el transporte independientemente del calendario y la procedencia."""
    try:
        stats = span_wire.audit_transport(row, SLOTS)
        require(stats['y1_packets'] == 2*SLOTS and not stats['y1_damaged']
                and not stats['y1_missing'], 'transporte Y1 incompleto para T1')
        return unpack(row)
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro T1 no verificable') from exc
