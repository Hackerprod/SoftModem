# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reconstruye los dos envios Y1 y el informe unico de cada banco de SPAN."""
from collections import Counter
import re

# Y1 conserva el cuerpo de 80 bytes mas 7H7B y el CRC de X1, no sus versiones.
from epoch_wire import BODY, CRC, PACKET_SIZE, TEXT_SIZE, decode
from margin_host import require
from reuse_host import SLOTS
from reusehold_host import SLOTS as HOLD_SLOTS
from sign_wire import ANCH, JOIN_FLAGS, LEGACY, PH_FLAGS, PH_VALUES, QUAL, SMT, lines

VERSIONS = (3, 131)
END = re.compile(rb'Y1END count=(0|[1-9][0-9]*) err=(0|[1-9][0-9]*)')
PREVIOUS = LEGACY + (b'S1', b'EPOCH', b'X1', b'SPAN')
SPAN_FLAGS = ('b', 'applied', 'parity', 'err', 'done')
SPAN_WORDS = ('t23a', 't23b', 't11a', 't11b', 'd11a', 'edge', 'd11b')
SPAN_COUNTS = ('n4', 'n8', 'n23', 'updates11', 'held11', 'tail16')
SPAN_VALUES = SPAN_WORDS + SPAN_COUNTS
GROUPS = ('ph', 'join', 'qual', 'anch', 'smt', 'span')

BANK_COUNTS = ('n', 'ok', 'put', 'get', 'clear', 'err', 'cmp', 'bad')
BANK_CYCLES = ('orig', 'save', 'load', 'wipe')
BANK_FIELDS = ('shadow',) + BANK_COUNTS + BANK_CYCLES
BANK_LINE = re.compile(b'BANK' + b''.join(
    b' ' + name.encode('ascii') + rb'=(0|[1-9][0-9]*)' for name in BANK_FIELDS))


def unpack(values):
    """Separa los indicadores de los contadores sin admitir bits reservados."""
    def flags(names, bits):
        return {name: (bits >> bit) & 1 for bit, name in enumerate(names)}

    def fields(names, numbers):
        return dict(zip(names, numbers, strict=True))

    _, i, ph = values[:3]
    joint, span = values[9], values[43]
    require(joint < 32 and span < 32, f'banderas Y1 reservadas en {i}')
    return {
        'ph': dict(i=i, **flags(PH_FLAGS, ph), **fields(PH_VALUES, values[3:9])),
        'join': dict(i=i, **flags(JOIN_FLAGS, joint)),
        'qual': dict(i=i, **fields(QUAL, values[10:23])),
        'anch': dict(i=i, b=joint >> 4, **fields(ANCH, values[23:26])),
        'smt': dict(i=i, **fields(SMT, values[26:36])),
        'span': dict(i=i, **flags(SPAN_FLAGS, span), **fields(SPAN_WORDS, values[36:43]),
                     **fields(SPAN_COUNTS, values[44:])),
    }


class Sweep:
    """Mantiene el orden y la cobertura de cada ronda para el plan elegido."""

    def __init__(self, slots=SLOTS):
        require(type(slots) is int and slots in (SLOTS, HOLD_SLOTS), 'plan Y1 invalido')
        self.slots = slots
        self.transport = dict(packets=[], damaged=0, missing=[[], []], count=None, err=None)
        self.last = (-1, -1)
        self.seen = [set(), set()]
        self.rows = {}

    def add(self, encoded):
        """Una copia danada no permite deducir el indice ni la ronda."""
        require(self.transport['count'] is None, 'Y1 despues de Y1END')
        values = decode(encoded)
        if values is None:
            self.transport['damaged'] += 1
            return
        version, i = values[:2]
        require(version in VERSIONS and i < self.slots, 'version o indice Y1 invalido')
        turn = VERSIONS.index(version)
        require((turn, i) > self.last, 'Y1 duplicado o desordenado')
        record = unpack(values)
        require(i not in self.rows or self.rows[i] == record, f'copias Y1 distintas en {i}')
        self.last = turn, i
        self.seen[turn].add(i)
        self.rows[i] = record
        self.transport['packets'].append(encoded.decode('ascii'))

    def finish(self, count, err):
        """Mantiene visibles los huecos de cada ronda aunque la otra los recupere."""
        require(self.transport['count'] is None, 'Y1END duplicado')
        require(type(count) is int and count in (0, self.slots) and type(err) is int,
                'contadores Y1END invalidos')
        indices = set(range(count))
        missing = [sorted(indices - seen) for seen in self.seen]
        self.transport.update(count=count, err=err, missing=missing)
        require(err == 0, 'error Y1END')
        require(set(self.rows) == indices, 'indices Y1 incompletos o inesperados')
        return {name: [self.rows[i][name] for i in range(count)] for name in GROUPS}


def audit_transport(row, slots=SLOTS):
    """Repite el transporte guardado y exige igualdad de cada entero reconstruido."""
    saved = row['transport']
    sweep = Sweep(slots)
    require(isinstance(saved, dict) and saved.keys() == sweep.transport.keys()
            and isinstance(saved['packets'], list) and len(saved['packets']) <= 2 * slots
            and type(saved['damaged']) is int and saved['damaged'] >= 0,
            'transporte Y1 invalido')
    for text in saved['packets']:
        require(type(text) is str and text.isascii(), 'texto Y1 guardado invalido')
        sweep.add(text.encode('ascii'))
    require(not sweep.transport['damaged'], 'paquete Y1 guardado danado')
    groups = sweep.finish(saved['count'], saved['err'])
    missing = saved['missing']
    require(missing == sweep.transport['missing']
            and all(type(i) is int for indices in missing for i in indices),
            'faltantes Y1 incorrectos')
    for name, expected in groups.items():
        require(row[name] == expected and all(type(v) is int for r in row[name] for v in r.values()),
                'reconstruccion Y1 incorrecta en ' + name)
    # Una copia recuperada sirve para diagnostico pero no completa ambas rondas.
    return Counter(y1_packets=len(saved['packets']), y1_damaged=saved['damaged'],
                   y1_missing=sum(map(len, missing)), y1_recovered=len(missing[0]))


class Reader:
    """Aparta Y1 y BANK antes de entregar las dos filas RUSE al lector comun."""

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
        """Exige un BANK entre Y1END y el primer RUSE incluso sin posiciones."""
        seen_ruse = False
        for line in lines(stream, start):
            tag = line.lstrip()
            require(not tag.startswith(PREVIOUS), 'grupo anterior incompatible con Y1')
            if 'bank' in self.row and not seen_ruse:
                require(line.startswith(b'RUSE '), 'se esperaba RUSE tras BANK')
            if tag.startswith(b'Y1END'):
                match = END.fullmatch(line)
                require(match is not None, 'formato Y1END invalido')
                self.row.update(self.sweep.finish(*map(int, match.groups())))
            elif tag.startswith(b'Y1'):
                self.sweep.add(line[3:] if line.startswith(b'Y1 ') else b'')
            elif tag.startswith(b'BANK'):
                require(self.sweep.transport['count'] is not None and 'bank' not in self.row,
                        'BANK fuera de orden o duplicado')
                match = BANK_LINE.fullmatch(line)
                require(match is not None, 'formato BANK invalido')
                self.row['bank'] = dict(zip(BANK_FIELDS, map(int, match.groups()), strict=True))
            else:
                if tag.startswith(b'RUSE'):
                    require('bank' in self.row and line.startswith(b'RUSE '), 'falta BANK antes de RUSE')
                    seen_ruse = True
                if tag.startswith((b'GRID', b'MIB')):
                    require(seen_ruse, 'falta la secuencia Y1END BANK RUSE')
                yield line
        require(seen_ruse, 'falta la secuencia Y1END BANK RUSE')
