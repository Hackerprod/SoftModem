# SPDX-License-Identifier: AGPL-3.0-or-later
"""Valida los dos envios SO1 contra las filas binarias Y1 del mismo reinicio."""
import base64
import re
import struct
import zlib

from margin_host import require
from scratchhold_host import CALIBRATION, SLOTS
import span_wire

PACKET = struct.Struct('<BBBBI6II')
VERSIONS = (2, 130)
GROUPS = 8
PER_GROUP = 6
PAIRS = GROUPS * PER_GROUP
COPIES = GROUPS * len(VERSIONS)
LINE = re.compile(rb'SO1 ([A-Za-z0-9+/]{48})')
END = re.compile(rb'SO1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')


def consume(row, line):
    """Recoge solo los cuerpos y los contadores. Los errores de placa se conservan."""
    saved = row['solo']
    y1 = row['transport']
    require(not y1['packets'] and not y1['damaged'] and y1['count'] is None,
            'SO1 posterior al inicio de Y1')
    require(saved['count'] is None, 'SO1 posterior al cierre')
    if line.lstrip().startswith(b'SO1END'):
        end = END.fullmatch(line)
        require(end is not None, 'formato SO1END incorrecto')
        saved.update(zip(('count', 'err'), map(int, end.groups()), strict=True))
    else:
        body = LINE.fullmatch(line)
        require(body is not None and len(saved['packets']) < COPIES, 'formato o cantidad SO1 incorrecta')
        saved['packets'].append(body[1].decode('ascii'))


def y1_crc(packets, group):
    """Encadena solo los doce cuerpos de 101 bytes tras validar cada CRC individual."""
    require(span_wire.BODY.size == 101 and span_wire.PACKET_SIZE == 105, 'formato Y1 incompatible')
    start = CALIBRATION + group * 2 * PER_GROUP
    checksum = 0
    for i in range(start, start + 2 * PER_GROUP):
        encoded = packets[i]
        require(type(encoded) is str and encoded.isascii(), 'texto de enlace Y1 incorrecto')
        decoded = span_wire.decode(encoded.encode('ascii'))
        require(decoded is not None and decoded[:2] == (span_wire.VERSIONS[0], i),
                'orden o CRC de enlace Y1 incorrecto')
        # Con el CRC LE al final de cada fila, el residuo conjunto seria constante.
        checksum = zlib.crc32(span_wire.BODY.pack(*decoded), checksum)
    return checksum


def pairs(row):
    """Exige dos copias identicas y devuelve los 48 estados y sus ciclos exactos."""
    saved = row['solo']
    require(isinstance(saved, dict) and set(saved) == {'packets', 'count', 'err'}
            and type(saved['count']) is int and saved['count'] == PAIRS
            and type(saved['err']) is int and saved['err'] == 0, 'cierre SO1END incompleto o con error')
    packets = saved['packets']
    require(isinstance(packets, list) and len(packets) == COPIES, 'rondas SO1 incompletas')
    y1 = row['transport']['packets']
    require(isinstance(y1, list) and len(y1) == 2 * SLOTS, 'rondas Y1 incompletas para SO1')
    primary = []
    for pos, text in enumerate(packets):
        turn, group = divmod(pos, GROUPS)
        require(type(text) is str and text.isascii() and len(text) == 48, 'cuerpo SO1 incorrecto')
        raw = base64.b64decode(text, validate=True)
        require(len(raw) == PACKET.size and base64.b64encode(raw).decode('ascii') == text,
                'base64 SO1 no canonico')
        version, index, mode, reserved, link, *words, crc = PACKET.unpack(raw)
        require(zlib.crc32(raw[:-4]) == crc, 'CRC SO1 incorrecto')
        require((version, index, mode, reserved) == (VERSIONS[turn], group, row['mode'], 0)
                and mode in (2, 3), 'orden, modo o reserva SO1 incorrectos')
        if turn == 0:
            require(link == y1_crc(y1, group), f'enlace SO1 a Y1 incorrecto en grupo {group}')
            primary.append((link, words))
        else:
            require(primary[group] == (link, words), f'copias SO1 distintas en grupo {group}')
    return tuple((word & 255, word >> 8) for _, words in primary for word in words)
