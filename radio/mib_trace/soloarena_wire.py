# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reconstruye SO1 de SOLOARENA sin convertir un error de sonda en duracion."""
import base64
from dataclasses import dataclass
import zlib

from margin_host import require
from solo_wire import COPIES, GROUPS, PACKET, PAIRS, PER_GROUP, SLOTS, y1_crc
import span_wire
from truth_metrics import ERRORS

VERSIONS = (3, 131)
BAD = 0x8A
UNKNOWN, OWN, ARENA = range(3)
ORIGINS = ('sin_confirmar', 'propio', 'temporal')
CAUSES = ('entrada', 'asignacion', 'contexto', 'ocupacion', 'trabajadores',
          'reserva_entrada', 'reserva_decodificador', 'origen', 'turbo',
          'limpieza', 'validacion_final', 'identidad', 'duracion')


@dataclass(frozen=True)
class Probe:
    """Solo una medicion completa lleva ciclos y un origen comun confirmado."""
    state: int
    cycles: int | None
    primary: int
    shadow: int
    cause: int = 0


def probe(word, temporary):
    """Interpreta los tres bytes altos segun el estado y exige la mascara de cada pareja."""
    state, payload = word & 255, word >> 8
    if state == BAD:
        cause, primary, shadow = payload.to_bytes(3, 'little')
        require(not temporary, 'origen temporal marcado en error SO1')
        require(1 <= cause <= len(CAUSES) and primary in (UNKNOWN, OWN, ARENA)
                and shadow in (UNKNOWN, OWN, ARENA), 'causa u origen SO1 invalido')
        return Probe(state, None, primary, shadow, cause)
    if not state:
        require(not temporary and not payload, 'origen o duracion en ausencia SO1')
        return Probe(0, None, UNKNOWN, UNKNOWN)
    require(not state & 128 and 1 <= state & 15 <= 9 and payload,
            'estado o duracion SO1 invalido')
    origin = ARENA if temporary else OWN
    return Probe(state, payload, origin, origin)


def groups(row):
    """Valida ambas copias byte a byte salvo version y CRC y enlaza doce cuerpos Y1."""
    saved = row['solo']
    require(isinstance(saved, dict) and set(saved) == {'packets', 'count', 'err'}
            and type(saved['count']) is int and saved['count'] == PAIRS
            and type(saved['err']) is int and saved['err'] >= 0, 'cierre SO1END incorrecto')
    packets = saved['packets']
    require(isinstance(packets, list) and len(packets) == COPIES, 'rondas SO1 incompletas')
    require(type(row['mode']) is int and row['mode'] in (2, 3), 'modo SO1 incorrecto')
    y1 = row['transport']['packets']
    require(isinstance(y1, list) and len(y1) == 2*SLOTS, 'rondas Y1 incompletas para SO1')
    first = []
    for pos, text in enumerate(packets):
        turn, group = divmod(pos, GROUPS)
        require(type(text) is str and text.isascii() and len(text) == 48, 'cuerpo SO1 incorrecto')
        raw = base64.b64decode(text, validate=True)
        require(len(raw) == PACKET.size and base64.b64encode(raw).decode('ascii') == text,
                'base64 SO1 no canonico')
        version, index, mode, mask, link, *words, crc = PACKET.unpack(raw)
        require(zlib.crc32(raw[:-4]) == crc, 'CRC SO1 incorrecto')
        require((version, index, mode) == (VERSIONS[turn], group, row['mode']),
                'orden, version o modo SO1 incorrecto')
        require(mask < 1 << PER_GROUP, 'bits altos de mascara SO1')
        if turn == 0:
            require(link == y1_crc(y1, group), f'enlace SO1 a Y1 incorrecto en grupo {group}')
            first.append((mask, link, words))
        else:
            require(first[group] == (mask, link, words), f'copias SO1 distintas en grupo {group}')
    return first


def diagnostic(row):
    """Audita el transporte aun con err positivo y sin confiar en el estado final del reinicio."""
    try:
        stats = span_wire.audit_transport(row, SLOTS)
        require(stats['y1_packets'] == 2*SLOTS and not stats['y1_damaged']
                and not stats['y1_missing'], 'transporte Y1 incompleto para SO1')
        return tuple(probe(word, mask & (1 << bit))
                     for mask, _, words in groups(row) for bit, word in enumerate(words))
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('transporte SOLOARENA no verificable') from exc


def admitted(row):
    """Rechaza los errores aunque el cierre declare cero y conserva la reserva entre ausencias."""
    probes = diagnostic(row)
    require(not row['solo']['err'] and not any(p.cause for p in probes),
            'SO1END o sonda con error')
    own = False
    for j, p in enumerate(probes):
        if p.state:
            require(not own or p.primary == OWN, f'paso de propio a temporal en pareja {j}')
            own = p.primary == OWN
    return probes


def measurements(probes):
    """Entrega al analizador de SOLO solo estados y ciclos sin metadatos de error."""
    require(all(not p.cause for p in probes), 'error SO1 sin duracion medible')
    return tuple((p.state, p.cycles if p.state else 0) for p in probes)


def pairs(row):
    """Suministra al analizador previo las 48 parejas de la version nueva."""
    return measurements(admitted(row))
