# SPDX-License-Identifier: AGPL-3.0-or-later
"""Verifica F1 contra las dos rondas de COAST y conserva cada decision de CFI."""
import base64
import re
import struct
from typing import NamedTuple
import zlib

import coast_wire as coast
from margin_host import require
from truth_metrics import ERRORS

VERSIONS = (4, 132)
LINKS = 3
GROUPS = coast.PAIRS // LINKS
COPIES = len(VERSIONS) * GROUPS
MEASURE = struct.Struct('<BhH')
LINE = re.compile(rb'F1 ([A-Za-z0-9+/]{96})')
END = re.compile(rb'F1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')
CFI_MASK, TIE, VALID = 3, 4, 8


class Measurement(NamedTuple):
    """Los dos valores de calidad conservan las unidades enteras del instrumento."""
    cfi: int
    tie: bool
    merit: int
    margin: int


def _body(text, tag):
    """Verifica el paquete completo antes de extraer sus 68 bytes sin el CRC."""
    require(type(text) is str and text.isascii() and len(text) == 96, f'texto {tag} invalido')
    raw = base64.b64decode(text, validate=True)
    require(len(raw) == 72 and base64.b64encode(raw).decode('ascii') == text,
            f'base64 {tag} no canonico')
    require(zlib.crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little'), f'CRC {tag} incorrecto')
    return raw[:-4]


def _link(row, turn, group):
    """Incluye la version de cada C1 de esta ronda y excluye sus cuatro bytes de CRC."""
    packets = row['coast']['packets']
    start = turn*coast.PAIRS + LINKS*group
    checksum = 0
    for j in range(LINKS):
        raw = _body(packets[start+j], 'C1')
        require(tuple(raw[:4]) == (coast.VERSIONS[turn], LINKS*group+j, row['mode'], row['inv']),
                f'orden o cabecera C1 incorrecta para F1 en {group}')
        checksum = zlib.crc32(raw, checksum)
    return checksum


def _measurement(state, merit, margin):
    """Un empate real elige el primer maximo y el redondeo solo puede ocultar un margen."""
    cfi, tie = state & CFI_MASK, bool(state & TIE)
    require(state & VALID and state < 16 and cfi != 0, 'estado F1 invalido')
    require(-10000 <= merit <= 10000 and margin <= 20000, 'medida F1 fuera de rango')
    require(not tie or (not margin and cfi != 3), 'empate F1 incompatible con el maximo estricto')
    return Measurement(cfi, tie, merit, margin)


def _packet(row, pos, text):
    """Valida cada copia con su enlace propio antes de comparar solo las doce medidas."""
    turn, group = divmod(pos, GROUPS)
    raw = _body(text, 'F1')
    version, index, mode, inv, link = coast.HEADER.unpack_from(raw)
    require((version, index, mode, inv) == (VERSIONS[turn], group, row['mode'], row['inv']),
            f'orden, version, modo o inversion F1 incorrecto en {group}')
    require(link == _link(row, turn, group), f'enlace F1 a C1 incorrecto en {group}')
    values = raw[coast.HEADER.size:]
    if turn:
        first = _body(row['focal']['packets'][group], 'F1')
        require(values == first[coast.HEADER.size:], f'copias F1 distintas en {group}')
    return tuple(_measurement(*fields) for fields in MEASURE.iter_unpack(values))


def check_closed(row):
    """No acepta cierres parciales ni contadores booleanos que comparen como enteros."""
    saved = row['focal']
    require(isinstance(saved, dict) and set(saved) == {'packets', 'count', 'err'}
            and type(saved['count']) is int and saved['count'] == GROUPS
            and type(saved['err']) is int and saved['err'] == 0, 'cierre F1END incompleto o con error')
    require(isinstance(saved['packets'], list) and len(saved['packets']) == COPIES,
            'rondas F1 incompletas')


def consume(row, line):
    """Incorpora solo paquetes verificados entre el cierre de C1 y el comienzo de Y1."""
    saved, c1, y1 = row['focal'], row['coast'], row['transport']
    require(c1['count'] == coast.PAIRS and c1['err'] == 0 and len(c1['packets']) == coast.COPIES,
            'falta C1 completo antes de F1')
    require(not y1['packets'] and not y1['damaged'] and y1['count'] is None, 'F1 tras el inicio de Y1')
    require(saved['count'] is None, 'F1 tras el cierre')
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
    """Reconstruye PH8 a PH103 en orden logico sin inferir asignaciones desde la mascara."""
    try:
        check_closed(row)
        observations = coast.unpack(row)
        pairs = []
        for pos, text in enumerate(row['focal']['packets']):
            measures = _packet(row, pos, text)
            if pos < GROUPS:
                pairs.extend(zip(measures[::2], measures[1::2], strict=True))
        for x, (a, b) in zip(observations, pairs, strict=True):
            if x.identity or not x.changed:
                require(a == b, f'medidas F1 distintas con igual inicio o identidad en PH{x.i}')
            for arm, value in ((x.a, a), (x.b, b)):
                require(not arm.grant or value.cfi == arm.cfi,
                        f'CFI F1 incompatible con la asignacion en PH{x.i}')
        return tuple(pairs)
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro F1 no verificable') from exc
