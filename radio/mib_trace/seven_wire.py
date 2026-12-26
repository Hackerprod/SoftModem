# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lee F1 de seis bytes y valida testigos SEVEN sobre C1 compartido."""
import base64
import re
import zlib
from unittest.mock import patch
from typing import NamedTuple

import coast_wire as coast
import span_wire
from margin_host import require
from truth_metrics import ERRORS

VERSIONS = (6, 134)
C1_VERSIONS = (4, 132)
LINKS = 3
GROUPS = 16
COPIES = len(VERSIONS) * GROUPS
LINE = re.compile(rb'F1 ([A-Za-z0-9+/]{112})')
END = re.compile(rb'F1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')


class Measurement(NamedTuple):
    """Una lectura compacta preserva calidad de control, dispersion y coherencia."""
    cfi: int
    tie: bool
    merit: int
    margin: int
    d: int
    c: int


def _body(text, tag):
    """Rechaza texto no canonico, longitudes inesperadas y CRC antes de interpretarlo."""
    require(type(text) is str and text.isascii() and len(text) == 112, f'texto {tag} invalido')
    raw = base64.b64decode(text, validate=True)
    require(len(raw) == 84 and base64.b64encode(raw).decode('ascii') == text,
            f'base64 {tag} no canonico')
    require(zlib.crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little'), f'CRC {tag} incorrecto')
    return raw[:-4]


def _link(row, turn, group):
    """Enlaza cada grupo a tres cuerpos C1 originales de su misma ronda."""
    packets = row['coast']['packets']
    start = turn * coast.PAIRS + LINKS * group
    checksum = 0
    for j in range(LINKS):
        text = packets[start + j]
        require(type(text) is str and text.isascii() and len(text) == 96, 'texto C1 invalido')
        raw = base64.b64decode(text, validate=True)
        require(len(raw) == 72 and base64.b64encode(raw).decode('ascii') == text,
                'base64 C1 no canonico')
        require(zlib.crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little'), 'CRC C1 incorrecto')
        version, index, mode, inv, _link = coast.HEADER.unpack_from(raw)
        require((version, index, mode, inv) ==
                (C1_VERSIONS[turn], LINKS * group + j, row['mode'], row['inv']),
                f'orden o cabecera C1 incorrecta para F1 grupo {group}')
        checksum = zlib.crc32(raw[:-4], checksum)
    return checksum


def _measurement(raw):
    """Valida cada campo de 48 bits sin convertir valores ausentes en ceros."""
    require(type(raw) is bytes and len(raw) == 6, 'longitud de medida F1 incorrecta')
    value = int.from_bytes(raw, 'little')
    require(value >> 48 == 0, 'bits altos reservados en F1')
    cfi, tie, valid = value & 3, bool(value & 4), bool(value & 8)
    merit_raw, margin = (value >> 4) & 0x7fff, (value >> 19) & 0x7fff
    merit = merit_raw - 0x8000 if merit_raw & 0x4000 else merit_raw
    d, c = (value >> 34) & 0x7f, (value >> 41) & 0x7f
    require(valid and 1 <= cfi <= 3, 'estado o CFI F1 invalido')
    require(-10000 <= merit <= 10000 and margin <= 20000, 'merito o margen F1 fuera de rango')
    require(d <= 122 or d == 127, 'D F1 fuera de rango')
    require(c <= 127, 'C F1 fuera de rango')
    require(not tie or (margin == 0 and cfi != 3), 'empate F1 incompatible con el maximo estricto')
    if d == 127:
        require(tie and cfi == 1 and merit == 0 and margin == 0,
                'D cero F1 incompatible con decision de control')
    return Measurement(cfi, tie, merit, margin, d, c)


def _packet(row, pos, text):
    """Valida cabecera, enlace y las doce medidas de una ronda F1."""
    turn, group = divmod(pos, GROUPS)
    raw = _body(text, 'F1')
    version, index, mode, inv, link = coast.HEADER.unpack_from(raw)
    require((version, index, mode, inv) == (VERSIONS[turn], group, row['mode'], row['inv']),
            f'orden, version, modo o inversion F1 incorrecta en {group}')
    require(link == _link(row, turn, group), f'enlace F1 a C1 incorrecto en {group}')
    payload = raw[coast.HEADER.size:]
    require(len(payload) == 72, 'longitud del cuerpo F1 incorrecta')
    values = tuple(_measurement(payload[offset:offset + 6]) for offset in range(0, 72, 6))
    if turn:
        first = _body(row['focal']['packets'][group], 'F1')
        require(payload == first[coast.HEADER.size:], f'copias F1 distintas en {group}')
    return values


def check_closed(row):
    """Exige ambas rondas y un cierre integro aun cuando el JSON parezca completo."""
    saved = row['focal']
    require(isinstance(saved, dict) and set(saved) == {'packets', 'count', 'err'}
            and type(saved['count']) is int and saved['count'] == GROUPS
            and type(saved['err']) is int and saved['err'] == 0, 'cierre F1END incompleto o con error')
    require(isinstance(saved['packets'], list) and len(saved['packets']) == COPIES,
            'rondas F1 incompletas')


def consume(row, line):
    """Incorpora F1 solo despues del C1 completo y antes del primer Y1."""
    saved, c1, y1 = row['focal'], row['coast'], row['transport']
    require(c1['count'] == coast.PAIRS and c1['err'] == 0 and len(c1['packets']) == coast.COPIES,
            'falta C1 completo antes de F1')
    require(not y1['packets'] and not y1['damaged'] and y1['count'] is None,
            'F1 despues del inicio de Y1')
    require(saved['count'] is None, 'F1 despues del cierre')
    if line.lstrip().startswith(b'F1END'):
        match = END.fullmatch(line)
        require(match is not None, 'formato F1END incorrecto')
        saved.update(count=int(match[1]), err=int(match[2]))
        check_closed(row)
        return
    match = LINE.fullmatch(line)
    pos = len(saved['packets'])
    require(match is not None and pos < COPIES, 'formato o cantidad F1 incorrecta')
    text = match[1].decode('ascii')
    _packet(row, pos, text)
    saved['packets'].append(text)


def unpack(row):
    """Devuelve 96 pares tras validar inicio comun, F1 y el testigo B de C1."""
    try:
        check_closed(row)
        stats = span_wire.audit_transport(row, coast.SLOTS)
        require(stats['y1_packets'] == 2 * coast.SLOTS and not stats['y1_missing']
                and not stats['y1_damaged'], 'rondas Y1 incompletas para C1')
        c1 = _c1_packets(row)
        observations = _unpack_c1(row, c1)
        packets = tuple(_packet(row, pos, text) for pos, text in enumerate(row['focal']['packets']))
        pairs = []
        for group in packets[:GROUPS]:
            for offset in range(0, 12, 2):
                pairs.append((group[offset], group[offset + 1]))
        require(len(pairs) == len(observations) == 96, 'cantidad de pares F1 incorrecta')
        for x, (a, b) in zip(observations, pairs, strict=True):
            state = witness(row, x.i, c1)
            expected_treated = ((x.i - coast.CALIBRATION) // 2) % 6 != 0 or \
                (((x.i - coast.CALIBRATION) // 2 >= 24) ^ bool(row['inv']))
            require(x.a.start == x.b.start, f'inicio SEVEN distinto entre rutas en PH{x.i}')
            require((state == 0) == (not x.b.grant), f'estado de asignacion B incorrecto en PH{x.i}')
            if x.b.grant:
                require((state in (2, 3)) == expected_treated,
                        f'estado control/tratada incorrecto en PH{x.i}')
            require(x.a.grant == x.b.grant and x.a.mask == x.b.mask and
                    x.a.geometry == x.b.geometry and x.a.d0 == x.b.d0 and
                    x.a.t01 == x.b.t01 and x.a.t23 == x.b.t23,
                    f'asignacion, geometria o medidas base distintas en PH{x.i}')
            if x.identity or state in (0, 1, 2):
                require(x.a == x.b,
                        f'rutas SEVEN no identicas sin cambio efectivo en PH{x.i}')
            require(a == b, f'F1 SEVEN distinto entre rutas en PH{x.i}')
            for arm, measure in ((x.a, a), (x.b, b)):
                require(not arm.grant or measure.cfi == arm.cfi,
                        f'CFI F1 incompatible con la asignacion en PH{x.i}')
        return tuple(pairs)
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro F1 no verificable') from exc


def witness(row, ph, packets=None):
    """Lee el testigo de dos bits desde las copias C1 versionadas y selladas."""
    require(type(ph) is int and coast.CALIBRATION <= ph < coast.SLOTS,
            'PH fuera del testigo SEVEN')
    pair = 24 + (ph - coast.CALIBRATION) // 4
    shift = 2 * ((ph - coast.CALIBRATION) % 4)
    raw = (packets if packets is not None else _c1_packets(row, diagnostic=True))[pair]
    return (raw[64] >> shift) & 3


def _unpack_c1(row, packets=None):
    """Reutiliza validacion C1 con semantica de inicio compartido de SEVEN."""
    values, calibration, codes = [], bytearray(), []
    previous, arena = None, None
    for j, raw in enumerate(packets if packets is not None else _c1_packets(row)):
        _, a_data, b_data, clip, first, second, extra, _ = coast.PACKET.unpack(raw)
        require(extra < 64, f'bits reservados en C1 {j}')
        if j < coast.CAL.size:
            calibration.append(clip)
        elif j < 24:
            require(clip == 0, f'byte de calibracion reservado en C1 {j}')
        if j < coast.CAL.size and not j % 2:
            codes.append(extra & 15)
        else:
            require(not extra & 15, f'estado de calibracion reservado en C1 {j}')
        for h, (data, state) in enumerate(((a_data, first), (b_data, second))):
            i = coast.CALIBRATION + 2 * j + h
            ph, q, s, z = (row[k][i] for k in ('ph', 'qual', 'smt', 'span'))
            w = coast.window(ph)
            require(not w.issues and w.i == i, f'geometria SEVEN en PH{i}')
            start, k, t01, t23, t11, d0, d1, d11, ca, cb, rb, nr, cfi, rv, phase, ma, mb, flags = coast.ROW.unpack(data)
            apply = not w.lock and previous is not None and not coast.identity((i-coast.CALIBRATION)//2)
            expected = w.nominal + previous if apply else w.start
            require(not flags & coast.ERROR, f'error tecnico C1 en PH{i}')
            require(bool(flags & coast.FIRST) == coast.b_first((i-coast.CALIBRATION)//2, row['inv'], h)
                    and bool(flags & coast.IDENTITY) == coast.identity((i-coast.CALIBRATION)//2),
                    f'orden o identidad SEVEN en PH{i}')
            require(bool(flags & coast.APPLIED) == apply and start == expected,
                    f'inicio B causal incorrecto en PH{i}')
            ac, bc = state & 15, state >> 4
            coast.check_primary(row, i, ac)
            a = coast.Arm(start, q['k'], s['t01'], z['t23b'], z['t11b'], s['d0'], s['d1'],
                          z['d11b'], ca, q['rb'], q['nr'], q['cfi'], ph['rv'], ph['phase'],
                          ma, ac, q['n0'], q['n1'])
            b = coast.Arm(start, k, t01, t23, t11, d0, d1, d11, cb, rb, nr, cfi,
                          -1 if rv == 255 else rv, phase, mb, bc, *coast.components(rb, nr, cfi))
            planned = 2 * (row['mode'] - 2) + 4 * h
            coast.check_arm(a, planned, i, 'A')
            coast.check_arm(b, planned, i, 'B')
            require(bool(flags & coast.PREFIX) == bool(flags & coast.UPER) == b.accepted,
                    f'prefijo o UPER B en PH{i}')
            require(not bool(extra & (16 << h)) or a.grant or b.grant,
                    f'reserva sin asignacion en PH{i}')
            full = coast.identity((i - coast.CALIBRATION) // 2) or witness(row, i, packets) != 3
            compare = (full and a.grant) or (a.accepted and b.accepted)
            require(bool(flags & coast.COMPARED) == bool(flags & coast.EQUAL) == compare
                    and (not compare or a.k == b.k), f'comparacion de bytes C1 en PH{i}')
            x = coast.Observation(i, a, b, flags, bool(extra & (16 << h)), bool(w.lock), previous)
            if x.a.grant or x.b.grant:
                require(arena is None or arena == x.arena, f'reserva cambia en PH{i}')
                arena = x.arena
            if w.lock:
                previous = ph['cp']
            values.append(x)
    coast.audit_primary(row, values, coast.CAL.unpack(calibration), codes)
    require(len(values) == coast.SLOTS - coast.CALIBRATION, 'cantidad C1 SEVEN incorrecta')
    return tuple(values)


def _c1_packets(row, *, diagnostic=False):
    """Valida enlaces y copias con las dos versiones C1 de SEVEN."""
    with patch.object(coast, 'VERSIONS', (4, 132)):
        return coast.packets(row, diagnostic=diagnostic)
