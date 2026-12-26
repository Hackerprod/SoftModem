# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reconstruye los dos envios X1 de contadores publicos para EPOCH y HOLD."""
import base64
import binascii
from collections import Counter
import re
import struct
import zlib

from margin_host import require
from reuse_host import SLOTS
from reusehold_host import SLOTS as HOLD_SLOTS
from sign_wire import ANCH, CRC, JOIN_FLAGS, LEGACY, PH_FLAGS, PH_VALUES, QUAL, SMT, lines

# Los primeros 80 bytes conservan los cinco grupos comunes de SIGN.
BODY = struct.Struct('<BHBibbqhqB13hhBh10H7H7B')
PACKET_SIZE = BODY.size + CRC.size
TEXT_SIZE = 4 * ((PACKET_SIZE + 2) // 3)
VERSIONS = (2, 130)
END = re.compile(rb'X1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')
PREVIOUS = LEGACY + (b'S1', b'EPOCH')
EPOCH_FLAGS = ('b', 'applied', 'parity', 'err', 'done', 'parity11')
EPOCH_METRICS = ('t23a', 't23b', 't11p', 't11b', 'd11a', 'd11p', 'd11b')
EPOCH_COUNTS = ('n4', 'n8', 'n23', 'n11', 'nheld11', 'tail16')
EPOCH_VALUES = EPOCH_METRICS + EPOCH_COUNTS
GROUPS = ('ph', 'join', 'qual', 'anch', 'smt', 'epoch')


def decode(encoded):
    """Comprueba el formato canonico y el CRC antes de confiar en ronda e indice."""
    if len(encoded) != TEXT_SIZE:
        return None
    try:
        packet = base64.b64decode(encoded, validate=True)
    except binascii.Error:
        return None
    if len(packet) != PACKET_SIZE or base64.b64encode(packet) != encoded:
        return None
    body = packet[:BODY.size]
    if zlib.crc32(body) != CRC.unpack_from(packet, BODY.size)[0]:
        return None
    return BODY.unpack(body)


def unpack(values):
    """Separa las siete palabras de calidad de los indicadores y seis contadores."""
    def flags(names, bits):
        return {name: (bits >> bit) & 1 for bit, name in enumerate(names)}

    def fields(names, numbers):
        return dict(zip(names, numbers, strict=True))

    _, i, ph = values[:3]
    joint, epoch = values[9], values[43]
    require(joint < 32 and epoch < 64, f'reserved X1 flags at {i}')
    return {
        'ph': dict(i=i, **flags(PH_FLAGS, ph), **fields(PH_VALUES, values[3:9])),
        'join': dict(i=i, **flags(JOIN_FLAGS, joint)),
        'qual': dict(i=i, **fields(QUAL, values[10:23])),
        'anch': dict(i=i, b=joint >> 4, **fields(ANCH, values[23:26])),
        'smt': dict(i=i, **fields(SMT, values[26:36])),
        'epoch': dict(i=i, **flags(EPOCH_FLAGS, epoch), **fields(EPOCH_METRICS, values[36:43]),
                      **fields(EPOCH_COUNTS, values[44:])),
    }


class Sweep:
    """Fija la capacidad antes de leer y conserva las dos rondas por separado."""

    def __init__(self, slots=SLOTS):
        require(type(slots) is int and slots in (SLOTS, HOLD_SLOTS), 'invalid X1 plan')
        self.slots = slots
        self.transport = dict(packets=[], damaged=0, missing=[[], []], count=None, err=None)
        self.last = (-1, -1)
        self.seen = [set(), set()]
        self.rows = {}

    def add(self, encoded):
        """Una copia danada no identifica su posicion ni el orden de las restantes."""
        require(self.transport['count'] is None, 'X1 after X1END')
        values = decode(encoded)
        if values is None:
            self.transport['damaged'] += 1
            return
        version, i = values[:2]
        require(version in VERSIONS and i < self.slots, 'unknown X1 version or index')
        turn = VERSIONS.index(version)
        require((turn, i) > self.last, 'duplicate or unordered X1')
        record = unpack(values)
        require(i not in self.rows or self.rows[i] == record, f'conflicting X1 copies at {i}')
        self.last = turn, i
        self.seen[turn].add(i)
        self.rows[i] = record
        self.transport['packets'].append(encoded.decode('ascii'))

    def finish(self, count, err):
        """Conserva los huecos por ronda incluso si no hay copia sana de algun indice."""
        require(self.transport['count'] is None, 'duplicate X1END')
        require(type(count) is int and count in (0, self.slots) and type(err) is int,
                'invalid X1END counters')
        indices = set(range(count))
        missing = [sorted(indices - seen) for seen in self.seen]
        self.transport.update(count=count, err=err, missing=missing)
        require(err == 0, 'X1END error')
        require(set(self.rows) == indices, 'incomplete or unexpected X1 indices')
        return {name: [self.rows[i][name] for i in range(count)] for name in GROUPS}


def audit_transport(row, slots=SLOTS):
    """Reproduce las copias guardadas y coteja esquema y valor de cada grupo."""
    saved = row['transport']
    sweep = Sweep(slots)
    require(isinstance(saved, dict) and saved.keys() == sweep.transport.keys()
            and isinstance(saved['packets'], list) and len(saved['packets']) <= 2 * slots
            and type(saved['damaged']) is int and saved['damaged'] >= 0,
            'invalid X1 transport')
    for text in saved['packets']:
        require(type(text) is str and text.isascii(), 'invalid saved X1 text')
        sweep.add(text.encode('ascii'))
    require(not sweep.transport['damaged'], 'damaged saved X1 packet')
    groups = sweep.finish(saved['count'], saved['err'])
    missing = saved['missing']
    require(missing == sweep.transport['missing']
            and all(type(i) is int for indices in missing for i in indices),
            'wrong X1 missing copies')
    for name, expected in groups.items():
        require(row[name] == expected and all(type(v) is int for r in row[name] for v in r.values()),
                'X1 reconstruction mismatch ' + name)
    # Recuperar un indice permite el diagnostico. El dictamen exige ambas rondas integras.
    return Counter(x1_packets=len(saved['packets']), x1_damaged=saved['damaged'],
                   x1_missing=sum(map(len, missing)), x1_recovered=len(missing[0]))


class Reader:
    """Intercala X1 sin cambiar los lectores de PROBE ni de los controles de SI."""

    def __init__(self, cd, row, slots=SLOTS):
        self.cd = cd
        self.row = row
        self.sweep = Sweep(slots)
        row['transport'] = self.sweep.transport
        for name in GROUPS:
            row[name] = []

    def __getattr__(self, name):
        return getattr(self.cd, name)

    def records(self, stream, start):
        """Exige el cierre aun sin adquisicion y evita guardar lineas malformadas."""
        for line in lines(stream, start):
            # Clasificar con tolerancia al prefijo sin normalizar el paquete recibido.
            tag = line.lstrip()
            require(not tag.startswith(PREVIOUS), 'unexpected legacy counters in X1')
            if tag.startswith(b'X1END'):
                match = END.fullmatch(line)
                require(match is not None, 'malformed X1END')
                self.row.update(self.sweep.finish(*map(int, match.groups())))
            elif tag.startswith(b'X1'):
                self.sweep.add(line[3:] if line.startswith(b'X1 ') else b'')
            else:
                if tag.startswith((b'RUSE', b'GRID', b'MIB')):
                    require(self.sweep.transport['count'] is not None, 'missing X1END')
                yield line
        require(self.sweep.transport['count'] is not None, 'missing X1END')
