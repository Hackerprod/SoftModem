# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita G1 y lo vincula a ambas copias Y1, incluida la calibracion."""
import base64
from collections import Counter
import math
import re
import struct
from typing import NamedTuple
import zlib

import angle_wire
from confirmhold_host import CALIBRATION, SLOTS
from margin_host import require
from quality_host import GRID_PRBS
import span_wire
from truth_metrics import ERRORS

VERSIONS = (1, 129)
PAIRS = (SLOTS - CALIBRATION) // 2
COPIES = len(VERSIONS) * PAIRS
HEADER = struct.Struct('<BBBBI')
ROW = struct.Struct('<7Hh3f')
CAL = struct.Struct(f'<{CALIBRATION}H')
PACKET = struct.Struct('<8s28s28sBI')
LINE = re.compile(rb'G1 ([A-Za-z0-9+/]{92})')
END = re.compile(rb'G1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')
PLAN, PRESENT, APPLIED, ERROR, DEFINED, TAIL_U, TAIL_W, TAIL_PLUS, NULL_GAIN = (
    1 << bit for bit in range(9))
SCALE = 10000


class Observation(NamedTuple):
    """Mantiene los enteros originales y distingue R nula de R sin definir."""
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

    @property
    def z_minus(self):
        """Cuenta componentes inicialmente nulas que dejan de serlo en W."""
        return self.z_plus + self.zero_u - self.zero_w

    @property
    def weighted(self):
        """Identifica la rama usada para la unica decision primaria."""
        return bool(self.flags & APPLIED)


def weighted(j, inv):
    """Asigna la pareja completa antes de observar si hubo una asignacion."""
    return bool((j % 4 in (1, 2)) ^ inv)


def consume(row, line):
    """Conserva ambas copias y el cierre sin descartar los fallos declarados."""
    saved, y1 = row['gain'], row['transport']
    require(not y1['packets'] and not y1['damaged'] and y1['count'] is None,
            'G1 tras el inicio de Y1')
    require(saved['count'] is None, 'G1 tras el cierre')
    if line.lstrip().startswith(b'G1END'):
        match = END.fullmatch(line)
        require(match is not None, 'formato G1END incorrecto')
        saved.update(count=int(match[1]), err=int(match[2]))
    else:
        match = LINE.fullmatch(line)
        require(match is not None and len(saved['packets']) < COPIES,
                'formato o cantidad G1 incorrecta')
        saved['packets'].append(match[1].decode('ascii'))


def y1_crc(packets, j):
    """Tras los cuatro cuerpos de ANGLE se anaden los dos de calibracion si procede."""
    crc = angle_wire.y1_crc(packets, j)
    if j < CAL.size:
        i = j // 2
        for turn, version in enumerate(span_wire.VERSIONS):
            text = packets[turn*SLOTS + i]
            require(type(text) is str and text.isascii(), 'texto Y1 de calibracion invalido')
            fields = span_wire.decode(text.encode('ascii'))
            require(fields and fields[:2] == (version, i), 'orden o CRC Y1 de calibracion incorrecto')
            crc = zlib.crc32(span_wire.BODY.pack(*fields), crc)
    return crc


def geometry(q, i):
    """Cuenta parejas en las tres epocas y separa la mitad final de la ultima."""
    rb, nr, cfi = q['rb'], q['nr'], q['cfi']
    require(0 <= rb < rb+nr <= GRID_PRBS and 1 <= cfi <= 3, f'geometria G1 en PH{i}')
    dc = GRID_PRBS // 2
    center = max(0, min(rb+nr, dc+3) - max(rb, dc-3))
    first = (16, 12, 6)[cfi-1] * nr
    middle = 20*nr - 12*center
    final = 32*nr
    # El simbolo s7 pertenece a la segunda epoca y al segundo grupo de QUAL.
    require(q['n0'] == 4*(first + middle - 4*nr) and q['n1'] == 4*(4*nr + final),
            f'capacidades G1 y QUAL incompatibles en PH{i}')
    return 4*(first + middle + final), final // 2


def observation(row, i, raw):
    """Verifica ambas cuantizaciones, incluso si la primaria agota el CRC."""
    x = Observation(*ROW.unpack(raw))
    planned = weighted((i-CALIBRATION)//2, row['inv'])
    grant = row['ph'][i]['grant']
    require(grant == row['join'][i]['trust'] and grant in (0, 1), f'asignacion G1 en PH{i}')
    if not grant:
        require(raw == bytes([int(planned)]) + bytes(ROW.size-1),
                f'G1 sin asignacion o plan incorrecto en PH{i}')
        return None
    expected = PRESENT | (PLAN | APPLIED if planned else 0)
    require(x.flags & ~(DEFINED | TAIL_U | TAIL_W | TAIL_PLUS | NULL_GAIN) == expected,
            f'plan, presencia o error G1 en PH{i}')
    bits, n = geometry(row['qual'][i], i)
    tail = 4*n
    span = row['span'][i]
    require(16*span['tail16'] == tail, f'cola G1 incompatible en PH{i}')
    require(x.zero_u + x.clip_u <= bits and x.zero_w + x.clip_w <= bits,
            f'ceros y recortes G1 en PH{i}')
    require(0 <= x.z_plus <= min(x.zero_w, bits-x.zero_u)
            and 0 <= x.z_minus <= min(x.zero_u, bits-x.zero_w), f'transiciones G1 en PH{i}')
    for flag, count in ((TAIL_U, x.clip_u), (TAIL_W, x.clip_w), (TAIL_PLUS, x.z_plus)):
        require(count > 0 if x.flags & flag else count <= bits-tail,
                f'indicador de cola G1 {flag} en PH{i}')
    # Un recorte W y un cero nuevo son sucesos disjuntos para una misma componente.
    outside = (0 if x.flags & TAIL_W else x.clip_w) + (0 if x.flags & TAIL_PLUS else x.z_plus)
    require(outside <= bits-tail, f'capacidad G1 fuera de cola en PH{i}')
    require(abs(x.p11b) <= min(SCALE, span['t11b']+1), f'proyeccion P11B en PH{i}')
    require(all(math.isfinite(v) and v > 0 for v in (x.initial, x.final)),
            f'potencia G1 en PH{i}')
    # Once veinteavos suman el medio paso y el margen permitido para float32.
    nonzero = n - int(bool(x.flags & NULL_GAIN))
    require((20*x.c+11)*n >= 20*SCALE and (20*x.c-11)*n <= 20*SCALE*nonzero,
            f'concentracion C en PH{i}')
    if x.flags & DEFINED:
        # El firmware serializa R positiva o cero sin bit de signo.
        require(not raw[-1] & 128 and math.isfinite(x.r) and 0 <= x.r <= n,
                f'relacion R en PH{i}')
        return x
    require(raw[-4:] == bytes(4), f'R sin definir con bytes no nulos en PH{i}')
    return x._replace(r=None)


def audit_gap(row, values, calibration):
    """Reconstruye GAP segun CRC bruto, sin inferir la iteracion de cada lectura."""
    totals = Counter()
    for i, (ph, q, smt) in enumerate(zip(row['ph'], row['qual'], row['smt'], strict=True)):
        bits = q['n0'] + q['n1']
        if i < CALIBRATION:
            zero, clip = smt['zero'], calibration[i]
            require(0 <= zero <= bits and clip <= bits-zero and (ph['grant'] or not clip),
                    f'recorte de calibracion G1 en PH{i}')
        else:
            x = values[i-CALIBRATION]
            if x is None:
                zero = clip = 0
            else:
                zero, clip = (x.zero_w, x.clip_w) if x.weighted else (x.zero_u, x.clip_u)
        require(smt['zero'] == zero, f'ceros G1 y SMT incompatibles en PH{i}')
        side = 'a' if ph['crc'] else 'x'
        totals[side+'p'] += bits
        totals[side+'z'] += zero
        totals[side+'c'] += clip
        totals[side+'blocks'] += int(clip > 0)
    gap = row['gap']
    for side in ('a', 'x'):
        blocks = gap['cb'] + gap['cr'] if side == 'a' else gap['cx']
        require(gap[side+'e'] == gap[side+'p'] == totals[side+'p']
                and gap[side+'z'] == totals[side+'z'] and gap[side+'c'] == totals[side+'c']
                and blocks == totals[side+'blocks'], 'G1 y GAP incompatibles en ' + side)
    require(gap['cb'] <= gap['ub'] and gap['cr'] <= gap['ur'], 'bloques recortados GAP imposibles')


def unpack(row):
    """Devuelve PH8 a PH103 una vez verificados el orden, los enlaces y las copias."""
    saved = row['gain']
    require(isinstance(saved, dict) and set(saved) == {'packets', 'count', 'err'}
            and type(saved['count']) is int and saved['count'] == PAIRS
            and type(saved['err']) is int and saved['err'] == 0, 'cierre G1END incompleto o con error')
    packets = saved['packets']
    require(isinstance(packets, list) and len(packets) == COPIES, 'rondas G1 incompletas')
    require(type(row['mode']) is int and row['mode'] in (2, 3)
            and type(row['inv']) is int and row['inv'] in (0, 1), 'modo o inversion G1 invalido')
    first, values, calibration = [], [], bytearray()
    for pos, text in enumerate(packets):
        turn, j = divmod(pos, PAIRS)
        require(type(text) is str and text.isascii() and len(text) == 92, 'texto G1 invalido')
        raw = base64.b64decode(text, validate=True)
        require(len(raw) == PACKET.size and base64.b64encode(raw).decode('ascii') == text,
                'base64 G1 no canonico')
        header, a, b, cal, crc = PACKET.unpack(raw)
        require(zlib.crc32(raw[:-4]) == crc, f'CRC G1 incorrecto en pareja {j}')
        version, index, mode, inv, link = HEADER.unpack(header)
        require((version, index, mode, inv) == (VERSIONS[turn], j, row['mode'], row['inv']),
                f'orden, version, modo o inversion G1 incorrecto en pareja {j}')
        if turn:
            require(raw[1:-4] == first[j], f'copias G1 distintas en pareja {j}')
            continue
        first.append(raw[1:-4])
        require(link == y1_crc(row['transport']['packets'], j), f'enlace G1 a Y1 incorrecto en pareja {j}')
        if j < CAL.size:
            calibration.append(cal)
        else:
            require(cal == 0, f'byte de calibracion G1 reservado en pareja {j}')
        i = CALIBRATION + 2*j
        values.extend((observation(row, i, a), observation(row, i+1, b)))
    audit_gap(row, values, CAL.unpack(calibration))
    return tuple(values)


def admitted(row):
    """Permite auditar el transporte de forma independiente del informe de seleccion."""
    try:
        stats = span_wire.audit_transport(row, SLOTS)
        require(stats['y1_packets'] == 2*SLOTS and not stats['y1_damaged']
                and not stats['y1_missing'], 'transporte Y1 incompleto para G1')
        return unpack(row)
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro G1 no verificable') from exc
