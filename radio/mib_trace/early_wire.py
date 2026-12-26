# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lee el contrato EARLY sin aceptar versiones ni campos heredados."""
import base64
import re
import zlib
from unittest.mock import patch

import coast_wire as coast
import span_wire
import seven_wire as base
from margin_host import require

VERSIONS = (7, 135)
C1_VERSIONS = (5, 133)
GROUPS = 16
COPIES = 2 * GROUPS
LINKS = 3
LINE = re.compile(rb'F1 ([A-Za-z0-9+/]{112})')
END = re.compile(rb'F1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')


def check_closed(row):
    """Exige las dos rondas F1 completas y cierre sin errores."""
    saved = row.get('focal')
    require(isinstance(saved, dict) and set(saved) == {'packets', 'count', 'err'} and
            type(saved['count']) is int and saved['count'] == GROUPS and
            type(saved['err']) is int and saved['err'] == 0 and
            isinstance(saved['packets'], list) and len(saved['packets']) == COPIES,
            'cierre F1 EARLY incompleto o con error')


def consume(row, line):
    """Agrega F1 solo despues de C1 completo y antes del primer Y1."""
    saved, c1, y1 = row['focal'], row['coast'], row['transport']
    require(c1['count'] == coast.PAIRS and c1['err'] == 0 and
            len(c1['packets']) == coast.COPIES, 'falta C1 completo antes de F1')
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


def _c1_packets(row):
    """Valida C1 con las versiones EARLY y conserva la validacion Y1 compartida."""
    with patch.object(coast, 'VERSIONS', C1_VERSIONS):
        return coast.packets(row)


def _seal_body(text, size, label):
    """Exige base64 canonico, longitud fija y CRC antes de leer campos."""
    require(type(text) is str and text.isascii(), f'texto {label} invalido')
    raw = base64.b64decode(text, validate=True)
    require(len(raw) == size and base64.b64encode(raw).decode('ascii') == text,
            f'base64 {label} no canonico')
    require(zlib.crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little'), f'CRC {label} incorrecto')
    return raw[:-4]


def _fields(raw):
    """Desempaqueta los cuatro campos de doce bits en orden little endian."""
    value = int.from_bytes(raw, 'little')
    fields = tuple((value >> (12 * index)) & 0xfff for index in range(4))
    missing = tuple(field == 4095 for field in fields)
    require(all(missing) or not any(missing), '4095 mixto en calidad EARLY')
    require(all(field <= 4095 for field in fields), 'campo EARLY fuera de doce bits')
    return fields


def _check_change_scope(a, b, quality, identity, state, ph):
    """Solo state 3 fuera de identidad puede producir diferencias observadas."""
    if identity or state in (0, 1, 2):
        require(a == b and quality[0] == quality[1],
                f'identidad o cambio nulo alterado en PH{ph}')


def _check_state(state, grant, expected_treated, ph):
    """Enlaza el testigo C1 con asignacion y tratamiento del calendario."""
    require((state == 0) == (not grant), f'estado de asignacion B incorrecto en PH{ph}')
    if grant:
        require((state in (2, 3)) == expected_treated,
                f'estado control/tratada incorrecto en PH{ph}')


def _check_transport(stats):
    """Rechaza transporte Y1 ausente o danado antes de validar las observaciones."""
    require(stats['y1_packets'] == 2 * coast.SLOTS and not stats['y1_missing'] and
            not stats['y1_damaged'], 'rondas Y1 incompletas para C1 EARLY')


def _packet(row, pos, text):
    """Valida una fila F1: control A de seis bytes y calidad B de seis bytes."""
    turn, group = divmod(pos, GROUPS)
    raw = _seal_body(text, 84, 'F1')
    version, index, mode, inv, link = coast.HEADER.unpack_from(raw)
    require((version, index, mode, inv) == (VERSIONS[turn], group, row['mode'], row['inv']),
            f'version, orden, modo o inversion F1 incorrectos en {group}')
    packets = row['coast']['packets']
    checksum = 0
    start = turn * coast.PAIRS + LINKS * group
    for offset in range(LINKS):
        parent = _seal_body(packets[start + offset], 72, 'C1')
        checksum = zlib.crc32(parent, checksum)
    require(link == checksum, f'enlace F1 a C1 incorrecto en {group}')
    payload = raw[coast.HEADER.size:]
    require(len(payload) == 72, 'longitud F1 EARLY incorrecta')
    result = []
    for offset in range(0, 72, 12):
        control = base._measurement(payload[offset:offset + 6])
        quality = _fields(payload[offset + 6:offset + 12])
        result.append((control, quality))
    if turn:
        first = _seal_body(row['focal']['packets'][group], 84, 'F1')
        require(payload == first[coast.HEADER.size:], f'copias F1 distintas en {group}')
    return tuple(result)


def unpack(row):
    """Devuelve 96 pares despues de validar C1, F1, enlaces y restricciones EARLY."""
    check_closed(row)
    _check_transport(span_wire.audit_transport(row, coast.SLOTS))
    saved = row['focal']
    packets = _c1_packets(row)
    observations = base._unpack_c1(row, packets)
    decoded = tuple(_packet(row, index, text) for index, text in enumerate(saved['packets']))
    pairs = tuple(pair for group in decoded[:GROUPS] for pair in group)
    require(len(observations) == len(pairs) == 96, 'cantidad de observaciones EARLY incorrecta')
    for observation, pair in zip(observations, pairs, strict=True):
        control, quality = pair
        state = base.witness(row, observation.i, packets)
        a, b = observation.a, observation.b
        j = (observation.i - coast.CALIBRATION) // 2
        expected_treated = j % 6 != 0 or bool((j >= 24) ^ bool(row['inv']))
        _check_state(state, b.grant, expected_treated, observation.i)
        require(a.start == b.start and a.grant == b.grant and a.mask == b.mask and
                a.geometry == b.geometry and a.t01 == b.t01 and a.t23 == b.t23 and
                a.t11 == b.t11 and a.d1 == b.d1 and a.d11 == b.d11 and a.rv == b.rv and
                a.phase == b.phase and a.k == b.k and a.cfi == b.cfi,
                f'control, k o geometria distintos en PH{observation.i}')
        require((not a.grant or control.cfi == a.cfi) and
                (not b.grant or control.cfi == b.cfi),
                f'CFI de control incompatible en PH{observation.i}')
        _check_change_scope(a, b, quality, observation.identity, state, observation.i)
        if not a.grant:
            require(quality == (4095, 4095, 4095, 4095),
                    f'calidad presente sin asignacion en PH{observation.i}')
        else:
            require(all(value != 4095 for value in quality),
                    f'calidad ausente con asignacion en PH{observation.i}')
    return pairs
