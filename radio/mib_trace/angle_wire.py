# SPDX-License-Identifier: AGPL-3.0-or-later
"""Vincula las dos rondas AG1 a los cuatro cuerpos Y1 de cada pareja."""
import base64
import math
import re
import struct
import zlib

from confirmhold_host import CALIBRATION, SLOTS
from margin_host import require
import span_wire
from truth_metrics import ERRORS

VERSIONS = (1, 129)
PAIRS = (SLOTS - CALIBRATION) // 2
COPIES = len(VERSIONS) * PAIRS
PACKET = struct.Struct('<BBBBI24hI')
LINE = re.compile(rb'AG1 ([A-Za-z0-9+/]{80})')
END = re.compile(rb'AG1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')
NAMES = ('01A', '01B', '23A', '23B', '11A', '11B')
SCALE = 10000
NORM_ERROR = 1.25
ANGLE_ERROR = 0.00051


def consume(row, line):
    """Guarda solo las tramas y el cierre para poder auditar tambien un veto de placa."""
    saved, y1 = row['angle'], row['transport']
    require(not y1['packets'] and not y1['damaged'] and y1['count'] is None,
            'AG1 tras el inicio de Y1')
    require(saved['count'] is None, 'AG1 tras el cierre')
    if line.lstrip().startswith(b'AG1END'):
        match = END.fullmatch(line)
        require(match is not None, 'formato AG1END incorrecto')
        saved.update(count=int(match[1]), err=int(match[2]))
    else:
        match = LINE.fullmatch(line)
        require(match is not None and len(saved['packets']) < COPIES,
                'formato o cantidad AG1 incorrecta')
        saved['packets'].append(match[1].decode('ascii'))


def y1_crc(packets, pair):
    """Encadena por ronda y luego posicion, sin el CRC individual de cada cuerpo."""
    require(span_wire.BODY.size == 101 and span_wire.PACKET_SIZE == 105,
            'formato Y1 incompatible con AG1')
    checksum = 0
    start = CALIBRATION + 2 * pair
    for turn, version in enumerate(span_wire.VERSIONS):
        for i in (start, start + 1):
            text = packets[turn * SLOTS + i]
            require(type(text) is str and text.isascii(), 'texto Y1 invalido')
            fields = span_wire.decode(text.encode('ascii'))
            require(fields and fields[:2] == (version, i), 'orden o CRC Y1 incorrecto')
            checksum = zlib.crc32(span_wire.BODY.pack(*fields), checksum)
    return checksum


def observation(row, i, state, words):
    """Comprueba la asignacion y las seis correlaciones incluso para un CRC negativo."""
    grant = row['ph'][i]['grant']
    require(grant == row['join'][i]['trust'] == state and state in (0, 1),
            f'estado AG1 incompatible en PH{i}')
    if not state:
        require(not any(words), f'medidas AG1 sin asignacion en PH{i}')
        return None
    q, smt, span = (row[k][i] for k in ('qual', 'smt', 'span'))
    magnitudes = (q['t01'], smt['t01'], span['t23a'], span['t23b'], span['t11a'], span['t11b'])
    vectors = tuple(zip(words[::2], words[1::2], strict=True))
    for label, (x, y), t in zip(NAMES, vectors, magnitudes, strict=True):
        require(max(abs(x), abs(y)) <= SCALE and 0 <= t <= SCALE,
                f'rango AG1 {label} en PH{i}')
        require(abs(math.hypot(x, y) - t) <= NORM_ERROR, f'norma AG1 {label} en PH{i}')
    # La distancia cartesiana evita ambiguidades en el salto entre pi y menos pi.
    x, y = vectors[0]
    t, a = magnitudes[0], q['angle'] / 1000
    require(math.hypot(x - t * math.cos(a), y - t * math.sin(a)) <= NORM_ERROR + ANGLE_ERROR * t,
            f'direccion AG1 01A en PH{i}')
    return vectors


def unpack(row):
    """Entrega una sola copia solo si version, posicion, modo, cierre y enlace coinciden."""
    saved = row['angle']
    require(isinstance(saved, dict) and set(saved) == {'packets', 'count', 'err'}
            and type(saved['count']) is int and saved['count'] == PAIRS
            and type(saved['err']) is int and saved['err'] == 0, 'cierre AG1END incompleto o con error')
    packets = saved['packets']
    require(isinstance(packets, list) and len(packets) == COPIES, 'rondas AG1 incompletas')
    require(type(row['mode']) is int and row['mode'] in (2, 3), 'modo AG1 invalido')
    first, values = [], []
    for pos, text in enumerate(packets):
        turn, j = divmod(pos, PAIRS)
        require(type(text) is str and text.isascii() and len(text) == 80, 'texto AG1 invalido')
        raw = base64.b64decode(text, validate=True)
        require(len(raw) == PACKET.size and base64.b64encode(raw).decode('ascii') == text,
                'base64 AG1 no canonico')
        version, index, mode, mask, link, *words, crc = PACKET.unpack(raw)
        require(zlib.crc32(raw[:-4]) == crc, f'CRC AG1 incorrecto en pareja {j}')
        require((version, index, mode) == (VERSIONS[turn], j, row['mode']),
                'orden, version o modo AG1 incorrecto')
        require(mask < 16, 'bits altos de estado AG1')
        if turn:
            require(first[j] == raw[1:-4], f'copias AG1 distintas en pareja {j}')
            continue
        require(link == y1_crc(row['transport']['packets'], j), f'enlace AG1 a Y1 incorrecto en pareja {j}')
        first.append(raw[1:-4])
        i = CALIBRATION + 2 * j
        values.append(observation(row, i, mask & 3, words[:12]))
        values.append(observation(row, i+1, mask >> 2, words[12:]))
    return tuple(values)


def admitted(row):
    """Reproduce Y1 y devuelve PH8 a PH103 con seis pares P Q o None por ausencia."""
    try:
        stats = span_wire.audit_transport(row, SLOTS)
        require(stats['y1_packets'] == 2*SLOTS and not stats['y1_damaged']
                and not stats['y1_missing'], 'transporte Y1 incompleto para AG1')
        return unpack(row)
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro AG1 no verificable') from exc
