# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lee los dos envios S1 y reconstruye solo contadores de difusion publica."""
import base64
import binascii
from collections import Counter
import re
import struct
import time
import zlib

from margin_host import require
from reuse_host import SLOTS

BODY = struct.Struct('<BHBibbqhqB13hhBh10H15H')
CRC = struct.Struct('<I')
PACKET_SIZE = BODY.size + CRC.size
TEXT_SIZE = 4 * ((PACKET_SIZE + 2) // 3)
VERSIONS = (1, 129)
END = re.compile(rb'S1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')
LEGACY = (b'PH', b'JOIN', b'QUAL', b'ANCH', b'SMT', b'LATE', b'PORT', b'SIGN', b'E1')
PH_FLAGS = ('arm', 'ok', 'work', 'lock', 'grant', 'crc', 'uper', 'veto')
PH_VALUES = ('step', 'phase', 'rv', 'offset', 'cp', 'dt')
JOIN_FLAGS = ('mix', 'used', 'trust', 'accepted')
QUAL = ('rb', 'nr', 'cfi', 'k', 'n0', 'n1', 'd0', 'd1', 'f01', 'f23', 't01', 'angle', 'invalid')
ANCH = ('hz', 'n', 'delta')
SMT = ('b', 'applied', 'err', 'n0', 'n1', 'd0', 'd1', 't01', 'interior', 'zero')
SIGN_FLAGS = ('b', 'applied', 'parity', 'err', 'done')
SIGN_VALUES = ('n4', 'n8', 'n23', 't23a', 't23b', 'd8a', 'd8b', 'dra', 'drb',
               'n', 'z', 'both', 'add', 'fix')
GROUPS = ('ph', 'join', 'qual', 'anch', 'smt', 'sign')


def decode(encoded):
    """Descarta sin leer la version ni el indice si falla el formato o el CRC."""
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
    """Expande los campos del paquete en los mismos grupos de los lectores previos."""
    def flags(names, bits):
        return {name: (bits >> bit) & 1 for bit, name in enumerate(names)}

    def fields(names, numbers):
        return dict(zip(names, numbers, strict=True))

    _, i, ph = values[:3]
    joint, sign = values[9], values[36]
    require(joint < 32 and sign < 32, f'reserved S1 flags at {i}')
    return {
        'ph': dict(i=i, **flags(PH_FLAGS, ph), **fields(PH_VALUES, values[3:9])),
        'join': dict(i=i, **flags(JOIN_FLAGS, joint)),
        'qual': dict(i=i, **fields(QUAL, values[10:23])),
        'anch': dict(i=i, b=joint >> 4, **fields(ANCH, values[23:26])),
        'smt': dict(i=i, **fields(SMT, values[26:36])),
        'sign': dict(i=i, **flags(SIGN_FLAGS, sign), **fields(SIGN_VALUES, values[37:])),
    }


class Sweep:
    """Mantiene separadas las rondas de un unico reinicio sin guardar lineas danadas."""

    def __init__(self):
        self.transport = dict(packets=[], damaged=0, missing=[[], []], count=None, err=None)
        self.last = (-1, -1)
        self.seen = [set(), set()]
        self.rows = {}

    def add(self, encoded):
        """Una copia corrupta no puede fijar la ronda ni desplazar el ultimo indice."""
        require(self.transport['count'] is None, 'S1 after S1END')
        values = decode(encoded)
        if values is None:
            self.transport['damaged'] += 1
            return
        version, i = values[:2]
        require(version in VERSIONS and i < SLOTS, 'unknown S1 version or index')
        turn = VERSIONS.index(version)
        require((turn, i) > self.last, 'duplicate or unordered S1')
        record = unpack(values)
        require(i not in self.rows or self.rows[i] == record, f'conflicting S1 copies at {i}')
        self.last = turn, i
        self.seen[turn].add(i)
        self.rows[i] = record
        self.transport['packets'].append(encoded.decode('ascii'))

    def finish(self, count, err):
        """Informa las copias sin validar en cada ronda aunque falten ambas."""
        require(self.transport['count'] is None, 'duplicate S1END')
        require(type(count) is int and count in (0, SLOTS) and type(err) is int,
                'invalid S1END counters')
        missing = [sorted(set(range(count)) - indices) for indices in self.seen]
        self.transport.update(count=count, err=err, missing=missing)
        require(err == 0, 'S1END error')
        require(set(self.rows) == set(range(count)), 'incomplete or unexpected S1 indices')
        return {name: [self.rows[i][name] for i in range(count)] for name in GROUPS}


def audit_transport(row):
    """Repite la decodificacion del archivo y coteja cada contador reconstruido."""
    saved = row['transport']
    sweep = Sweep()
    require(isinstance(saved, dict) and saved.keys() == sweep.transport.keys()
            and isinstance(saved['packets'], list) and len(saved['packets']) <= 2 * SLOTS
            and type(saved['damaged']) is int and saved['damaged'] >= 0,
            'invalid S1 transport')
    for text in saved['packets']:
        require(type(text) is str and text.isascii(), 'invalid saved S1 text')
        sweep.add(text.encode('ascii'))
    require(not sweep.transport['damaged'], 'damaged saved S1 packet')
    groups = sweep.finish(saved['count'], saved['err'])
    missing = saved['missing']
    require(missing == sweep.transport['missing']
            and all(type(i) is int for indices in missing for i in indices),
            'wrong S1 missing copies')
    for name, expected in groups.items():
        require(row[name] == expected and all(type(v) is int for r in row[name] for v in r.values()),
                'S1 reconstruction mismatch ' + name)
    # Una linea danada no identifica su posicion. No sumar ese total a los huecos.
    return Counter(s1_packets=len(saved['packets']), s1_damaged=saved['damaged'],
                   s1_missing=sum(map(len, missing)), s1_recovered=len(missing[0]))


def lines(stream, start):
    """Conserva cada byte hasta LF salvo un unico CR terminal y limita la memoria."""
    pending = bytearray()
    while time.monotonic() - start < 90:
        pending.extend(stream.read(max(1, min(2048, stream.in_waiting))))
        while b'\n' in pending:
            line, _, pending = pending.partition(b'\n')
            require(len(line) <= 4096, 'oversized UART record')
            yield bytes(line).removesuffix(b'\r')
        require(len(pending) <= 4096, 'oversized UART record')


class Reader:
    """Interpone S1 antes de los lectores de PROBE y RUSE y conserva sus esquemas."""

    def __init__(self, cd, row):
        self.cd = cd
        self.row = row
        self.sweep = Sweep()
        row['transport'] = self.sweep.transport
        for name in GROUPS:
            row[name] = []

    def __getattr__(self, name):
        return getattr(self.cd, name)

    def records(self, stream, start):
        """Exige el cierre incluso en los reinicios que no llegaron a inspeccionar SI."""
        for line in lines(stream, start):
            # La clasificacion detecta prefijos desplazados sin normalizar el paquete.
            tag = line.lstrip()
            require(not tag.startswith(LEGACY), 'unexpected legacy counters in S1')
            if tag.startswith(b'S1END'):
                match = END.fullmatch(line)
                require(match is not None, 'malformed S1END')
                self.row.update(self.sweep.finish(*map(int, match.groups())))
            elif tag.startswith(b'S1'):
                self.sweep.add(line[3:] if line.startswith(b'S1 ') else b'')
            else:
                if tag.startswith((b'RUSE', b'GRID', b'MIB')):
                    require(self.sweep.transport['count'] is not None, 'missing S1END')
                yield line
