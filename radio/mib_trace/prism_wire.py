# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lee F1 de seis bytes y conserva las puertas originales de FOCAL."""
import base64
import re
import zlib
from typing import NamedTuple

import coast_wire as coast
from margin_host import require
from truth_metrics import ERRORS

VERSIONS = (5, 133)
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
                (coast.VERSIONS[turn], LINKS * group + j, row['mode'], row['inv']),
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
    """Devuelve 96 pares A/B logicos tras validar C1, F1 y sus decisiones compartidas."""
    try:
        check_closed(row)
        observations = coast.unpack(row)
        packets = tuple(_packet(row, pos, text) for pos, text in enumerate(row['focal']['packets']))
        pairs = []
        for group in packets[:GROUPS]:
            for offset in range(0, 12, 2):
                pairs.append((group[offset], group[offset + 1]))
        require(len(pairs) == len(observations) == 96, 'cantidad de pares F1 incorrecta')
        for x, (a, b) in zip(observations, pairs, strict=True):
            if x.identity or not x.changed:
                require(a == b, f'medidas F1 distintas con igual inicio o identidad en PH{x.i}')
            for arm, measure in ((x.a, a), (x.b, b)):
                require(not arm.grant or measure.cfi == arm.cfi,
                        f'CFI F1 incompatible con la asignacion en PH{x.i}')
        return tuple(pairs)
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro F1 no verificable') from exc
