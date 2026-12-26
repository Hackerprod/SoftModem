# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba TWIN con dos rondas sinteticas, archivos y un puerto exclusivamente en memoria."""
import base64
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
from io import StringIO
from itertools import count
import struct
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from angle_reader_test import in_memory
import balance_reader_test as base
import confirmhold_reader_test as old
import fine_host
import gain_reader_test as gain
from gain_reader_test import SAMPLE, link
import hold_host
import phase_host
import reusehold_host
from solo_reader_test import DIGEST, body
import span_wire
import twin_host as host
from twin_host import CONTROL, SERIES
import twin_metrics as metrics
import twin_wire as wire

A, B = SERIES
PLAN = {CONTROL: '00', A: '0011', B: '1100'}
BASE = dict(zip(PLAN, gain.PLAN, strict=True))
END = b'T1END count=48 err=0'
ALL = range(104)


def is_w(i, inv):
    """La secuencia de ocho posiciones no usa el plan del lector."""
    return ('UWWUWUUW', 'WUUWUWWU')[inv][(i-8) % 8] == 'W'


def control(i):
    """Se reservan dos posiciones al comienzo de cada grupo de doce tras calibrar."""
    return (i-8) % 12 in (0, 1)


def records(index=0, name=A, *, grants=ALL, accepted=None, second=None, same=(), calibration=None,
            first_own=104, steps=None, times=None, offsets=None, period=4800000, sfn=0, salt=None):
    """Calcula tiempos, decisiones, iteraciones y acumulados sin recurrir al lector TWIN."""
    inv, mode = int(PLAN[name][index]), index % 2
    if salt is None:
        salt = 70 + 10*list(PLAN).index(name)
    grants = set(grants)
    hits = {i for i in grants if i % 3 != 0} if accepted is None else set(accepted)
    other = {i for i in grants if i % 5 != 0} if second is None else set(second)
    used = {i for i in (1, 3, 5, 7) if i in grants and i-1 in grants and i-1 not in hits}
    lead = {i: salt+index+1 for i in ALL} | (offsets or {})
    delta = {i: 2 if i < 8 else 6 for i in range(1, 104)} | (steps or {})
    # llround sobre instantes positivos resuelve un medio ciclo hacia arriba.
    ticks = [int(period * (2*min(i, 7) + 6*max(i-7, 0)) + Fraction(1, 2)) for i in ALL]
    dt = {i: ticks[i]-ticks[i-1]+lead[i-1]-lead[i] for i in range(1, 104)} | (times or {})
    groups = gain.records(index, BASE[name], grants=grants, accepted=hits, used=used, salt=salt,
                          times=dt, steps=delta, offsets=lead)
    lines = [v for v in groups if not v.startswith(b'G1')]
    first = next(i for i, v in enumerate(lines) if v.startswith(b'Y1 '))
    counts = Counter(dict.fromkeys(('cb', 'cr', 'cx', 'ub', 'ur', 'az', 'xz', 'ac', 'xc',
                                    *(f'i{k}' for k in range(1, 9))), 0))
    clips, states, equal, data = bytearray(), [], [], []
    for i in ALL:
        grant, hit = i in grants, i in hits
        a = (i % 8 + 1 if hit else 9) if grant else 0
        if i < 8:
            clip = (calibration or {}).get(i, 0) if grant else 0
            clips.extend(clip.to_bytes(2, 'little'))
            zero = 0
            states.append(a)
        else:
            w = is_w(i, inv)
            ident = control(i)
            matches = grant and (ident or i in same)
            equal.append(int(matches))
            b = a if matches else (8-i % 8 if i in other else 9) if grant else 0
            states.append(a+16*b)
            flags = int(w)
            if grant:
                flags += 2 + 4*w + 16 + 512*hit + 3072*(b < 9) + 4096*(i < first_own)
                flags += 24576*(matches or (hit and b < 9)) + 32768*ident
            data.append(struct.pack('<7Hh3f', flags, *(SAMPLE if grant else [0]*10)))
            zero, clip = ((5, 1) if w else (2, 3)) if grant else (0, 0)
        if grant:
            side = 'a' if hit else 'x'
            counts[side+'z'] += zero
            counts[side+'c'] += clip
            counts['cx' if not hit else 'cb' if a < 5 else 'cr'] += int(clip > 0)
            if hit:
                counts[f'i{a}'] += 1
                counts['ub' if a < 5 else 'ur'] += 1
        for pos in (first+i, first+i+104):
            fields = list(span_wire.BODY.unpack(base64.b64decode(lines[pos][3:])[:101]))
            fields[35] = zero
            if i >= 8:
                fields[9] &= ~1
            lines[pos] = b'Y1 ' + body(span_wire.BODY.pack(*fields))

    # La extension se compara contra la primera lectura aceptada, aun al cruzar dos vueltas.
    frames = [sfn+2*mode+4*min(i, 7)+12*max(0, i-7) for i in sorted(hits)]
    turns = [t//1024-frames[0]//1024 for t in frames[1:]]
    later, stable = sum(t > 0 for t in turns), turns.count(0)
    for k, line in enumerate(lines):
        if not line.startswith((b'GAP ', b'HYP ', b'FULL ')):
            continue
        tag, *tokens = line.decode('ascii').split()
        fields = {key: int(v) for key, v in (token.split('=') for token in tokens)}
        if tag == 'GAP':
            fields.update(counts)
        elif tag == 'HYP':
            fields.update(present=len(hits), h2=stable, h3=later, h6=later, h8=stable)
        else:
            fields.update(cmp=len(turns), same=stable, block=stable, ext=len(hits))
        lines[k] = base.line(tag, list(fields), **fields)

    y1 = [base64.b64decode(line[3:]) for line in lines if line.startswith(b'Y1 ')]
    packets = []
    for version in (2, 130):
        for j in range(48):
            raw = bytes((version, j, mode+2, inv)) + link(y1, j).to_bytes(4, 'little')
            raw += data[2*j] + data[2*j+1]
            cal = states[j//2] if j in range(0, 16, 2) else 0
            extra = cal + 16*equal[2*j] + 32*equal[2*j+1]
            raw += bytes([clips[j] if j < 16 else 0, states[8+2*j], states[9+2*j], extra])
            packets.append(b'T1 ' + body(raw))
    return [*lines[:first], *packets, END, *lines[first:]]


def clock():
    """Evita toda espera real en el puerto simulado."""
    return SimpleNamespace(monotonic=count(time.monotonic(), 0.1).__next__, sleep=lambda n: None)


def replay(lines, index=0, name=A):
    """El lector recibe bytes fragmentados como en una sesion de placa."""
    row = dict(mode=2 + index % 2, inv=int(PLAN[name][index]), index=index+1,
               trace=[], ph=[], status='started')
    with host.configure(name), base.SyntheticStream(b'\r\n'.join(lines) + b'\r\n') as stream, \
            patch.object(phase_host, 'time', clock()):
        source = fine_host.InversePort(stream) if row['inv'] else stream
        phase_host.session(source, row, host.TwinRecords(base.cd, row))
    return row


def synthetic(index=0, name=A, **kwargs):
    """Genera un reinicio unico con sus contadores en memoria."""
    return replay(records(index, name, **kwargs), index, name)


def edit(row, j, offset, data, turns=(0, 1)):
    """Cada alteracion semantica vuelve a calcular el CRC de las copias elegidas."""
    packets = row['twin']['packets']
    for turn in turns:
        pos = j + 48*turn
        raw = bytearray(base64.b64decode(packets[pos])[:-4])
        raw[offset:offset+len(data)] = data
        packets[pos] = body(raw).decode('ascii')


def position(row, i, offset, data, turns=(0, 1)):
    """Ubica una medida en cualquiera de las dos posiciones de T1."""
    j, h = divmod(i-8, 2)
    edit(row, j, 8 + h*28 + offset, data, turns)


def flip(row, j, offset, mask):
    """Cambia los mismos bits en ambas copias con CRC exterior valido."""
    original = base64.b64decode(row['twin']['packets'][j])
    edit(row, j, offset, bytes([original[offset] ^ mask]))


def change(row, i, field, value):
    """Al modificar Y1 se regeneran los enlaces de T1 incluida la doble calibracion."""
    old.change(row, i, field, value)
    y1 = [base64.b64decode(p) for p in row['transport']['packets']]
    for j in ((2*i, 2*i+1) if i < 8 else ((i-8)//2,)):
        edit(row, j, 4, link(y1, j).to_bytes(4, 'little'))


def documents():
    """Mantiene los 70 barridos historicos separados de los diez nuevos."""
    files = gain.angle.documents()
    files['gaincheck.json'] = dict(order='23', sha256=DIGEST,
                                   sessions=[gain.synthetic(i, 'gaincheck.json') for i in range(2)])
    for name, inv in PLAN.items():
        rows = [synthetic(i, name) for i in range(len(inv))]
        files[name] = dict(order='23'*(len(inv)//2), sha256=DIGEST, sessions=rows)
    return files


class WireTests(unittest.TestCase):
    """Prueba representacion, enlaces, ambos pesos y el estado separado de controles."""

    @classmethod
    def setUpClass(cls):
        cls.row = synthetic()

    def test_order(self):
        """Cada celda tiene dos identidades y diez contrastes en ambas inversiones."""
        self.assertEqual(host.INVERSIONS, PLAN)
        for name, plan in PLAN.items():
            for i, inv in enumerate(map(int, plan)):
                row = synthetic(i, name)
                before = deepcopy(row)
                counts = host.validate(row, i, name)
                self.assertEqual(row, before)
                self.assertEqual(counts, Counter(Y1=208, T1=96, PROBE=4, SF5=104, SF6=104, pares=48,
                                                 completas=96, ausentes=0, identidades=16, comparaciones=80))
                self.assertEqual([p['sf'] for p in row['probe']],
                                 [5*(inv ^ (i % 2) ^ k) for k in (0, 0, 1, 1)])
                cells = Counter()
                for k, x in enumerate(wire.admitted(row), 8):
                    self.assertEqual(x[1:11], SAMPLE)
                    self.assertEqual(x.z_minus, 1)
                    self.assertEqual((x.weighted, x.same_input, x.identity, x.arena),
                                     (is_w(k, inv), control(k), control(k), True))
                    cells[x.identity, x.weighted, row['ph'][k]['phase'], row['span'][k]['parity']] += 1
                    a, b = k % 3 != 0, k % 5 != 0
                    self.assertEqual(x.primary, k % 8 + 1 if a else 9)
                    if control(k):
                        self.assertEqual(x.secondary, x.primary)
                        self.assertIsNone(x.outcome)
                        self.assertEqual((x.u, x.w), (None, a) if is_w(k, inv) else (a, None))
                    else:
                        self.assertEqual(x.secondary, 8-k % 8 if b else 9)
                        u, w = (b, a) if is_w(k, inv) else (a, b)
                        self.assertEqual(x.outcome, f'{int(u)}{int(w)}')
                self.assertEqual(len(cells), 16)
                self.assertTrue(all(n == (2 if k[0] else 10) for k, n in cells.items()))
                if name != CONTROL:
                    with self.assertRaisesRegex(ValueError, 'inversion'):
                        host.validate(row, i, B if name == A else A)
        for i in (True, -1, 1, 4):
            with self.assertRaises(ValueError):
                host.validate(self.row, i, A)

    def test_envelope(self):
        """No se mezclan protocolos, rondas, cierres, informes ni lineas con espacios."""
        lines = records()
        end = lines.index(END)
        first = end-96
        for pos, replacement in ((first, b' '+lines[first]), (first, lines[first]+b' '),
                                 (first, lines[first][:-1]+b'='), (first, lines[first][:-1]+b'\xff'),
                                 (end, END+b'\r'), (end, END+b' err=0'), (end, b'T1END count=048 err=0')):
            changed = lines.copy()
            changed[pos] = replacement
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                replay(changed)
        for pos in (first, first+48, end, end+1, end+105, end+209):
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                host.validate(replay(lines[:pos]+lines[pos+1:]), 0, A)
        for pos, extra in ((first, lines[first]), (first, lines[end+1]), (end, END),
                           (end+2, END), (end+209, lines[first]), (first, b'AG1 x'),
                           (end+1, b'TR1 x'), (end+2, b'BND x'), (first, b'X1 x'),
                           (first, b'SO1 x'), (end+1, b'GRID x'), (end+210, b'G1 x')):
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                replay([*lines[:pos], extra, *lines[pos:]])
        lines.insert(first+1, lines.pop(first-1))
        with self.assertRaisesRegex(ValueError, 'sondeos'):
            replay(lines)

    def test_closure(self):
        """El cierre con errores se conserva y no habilita un voto negativo."""
        for closure in (b'T1END count=47 err=0', b'T1END count=48 err=1'):
            lines = records()
            lines[lines.index(END)] = closure
            row = replay(lines)
            self.assertEqual(len(row['transport']['packets']), 208)
            with self.assertRaisesRegex(ValueError, 'T1END'):
                host.validate(row, 0, A)
        for fields in ({'err': False}, {'count': 48.0}, {'count': 0}, {'extra': []}, {'packets': None}):
            row = deepcopy(self.row)
            row['twin'].update(fields)
            with self.assertRaises(ValueError):
                host.validate(row, 0, A)
        for key in ('gain', 'angle', 'solo', 'truth', 'closure', 'boundary', 'otra'):
            with self.assertRaises(ValueError):
                host.validate(self.row | {key: {}}, 0, A)

    def test_rounds(self):
        """Se altera el CRC en todas las posiciones y cada campo del encabezado en los extremos."""
        row = deepcopy(self.row)
        packets = row['twin']['packets']
        for pos in range(96):
            original = packets[pos]
            raw = bytearray(base64.b64decode(original))
            raw[-1] ^= 1
            packets[pos] = base64.b64encode(raw).decode('ascii')
            with self.subTest(pos=pos), self.assertRaisesRegex(ValueError, 'CRC T1'):
                wire.unpack(row)
            packets[pos] = original
        for pos in (0, 47, 48, 95):
            original = packets[pos]
            for byte in (0, 1, 2, 3, 4, 8, 36, 64, 65, 66, 67):
                raw = bytearray(base64.b64decode(original)[:-4])
                raw[byte] ^= 1
                packets[pos] = body(raw).decode('ascii')
                with self.subTest(pos=pos, byte=byte), self.assertRaises(ValueError):
                    wire.unpack(row)
            for invalid in ('', original+'=', original[1:]+' ', original[:-1]+'=', '!'*96, None):
                packets[pos] = invalid
                with self.assertRaises(ValueError):
                    wire.unpack(row)
            packets[pos] = original
        for a, b in ((0, 1), (47, 48), (94, 95)):
            packets[a], packets[b] = packets[b], packets[a]
            with self.assertRaises(ValueError):
                wire.unpack(row)
            packets[a], packets[b] = packets[b], packets[a]

    def test_link(self):
        """Los octetos de calibracion vinculan dos indices cada uno y ambas rondas."""
        for i in (*range(8), 8, 9, 39, 40, 102, 103):
            row = deepcopy(self.row)
            old.change(row, i, 6, 31)
            with self.assertRaisesRegex(ValueError, 'enlace T1'):
                wire.admitted(row)
            if i < 8:
                y1 = [base64.b64decode(p) for p in row['transport']['packets']]
                edit(row, 2*i, 4, link(y1, 2*i).to_bytes(4, 'little'))
                with self.assertRaisesRegex(ValueError, 'enlace T1'):
                    wire.admitted(row)
        for pos in (0, 8, 103, 104, 112, 207):
            row = deepcopy(self.row)
            row['transport']['packets'].pop(pos)
            with self.assertRaises(ValueError):
                wire.admitted(row)

    def test_state(self):
        """En ambas mitades no se admite reserva de estado, error, prefijo o salida incorrectos."""
        for i in (8, 9, 10, 11, 12, 15, 103):
            j, h = divmod(i-8, 2)
            for bit in (0, 1, 2, 3, 9, 10, 11, 13, 14, 15):
                row = deepcopy(self.row)
                flip(row, j, 8+28*h+bit//8, 1 << (bit % 8))
                with self.subTest(i=i, bit=bit), self.assertRaises(ValueError):
                    wire.unpack(row)
            for code in (0, 10, 11, 12, 13, 14, 15):
                for shift in (0, 4):
                    row = deepcopy(self.row)
                    current = base64.b64decode(row['twin']['packets'][j])[65+h]
                    edit(row, j, 65+h, bytes([(current & ~(15 << shift)) | code << shift]))
                    with self.subTest(i=i, code=code, shift=shift), self.assertRaises(ValueError):
                        wire.unpack(row)
        for j in (0, 1, 15, 16, 47):
            for mask in (64, 128):
                row = deepcopy(self.row)
                flip(row, j, 67, mask)
                with self.assertRaisesRegex(ValueError, 'reservados'):
                    wire.unpack(row)

    def test_identity(self):
        """Las identidades con agotamiento y las coincidencias casuales exigen igualdad total."""
        row = synthetic(same=(10, 12, 103))
        values = wire.admitted(row)
        self.assertEqual([values[i-8].outcome for i in (8, 9, 10, 12, 103)],
                         [None, None, '11', '00', '11'])
        for i in (8, 9, 10, 12, 103):
            j, h = divmod(i-8, 2)
            changed = deepcopy(row)
            flip(changed, j, 9+28*h, 64)
            with self.assertRaisesRegex(ValueError, 'bytes'):
                wire.unpack(changed)
            if i in (8, 9, 12):
                changed = deepcopy(row)
                flip(changed, j, 67, 16 << h)
                with self.assertRaises(ValueError):
                    wire.unpack(changed)
            if i % 3:
                changed = deepcopy(row)
                a = values[i-8].primary
                edit(changed, j, 65+h, bytes([a + 16*(1 if a != 1 else 2)]))
                with self.assertRaisesRegex(ValueError, 'iteraciones'):
                    wire.unpack(changed)
        changed = deepcopy(self.row)
        flip(changed, 1, 67, 16)
        with self.assertRaisesRegex(ValueError, 'iteraciones'):
            wire.unpack(changed)

    def test_origin_and_no_grant(self):
        """Una ausencia no libera la reserva propia y no puede contener estado ni igualdad."""
        holes = (2, 8, 10, 11, 103)
        row = synthetic(grants=set(ALL)-set(holes), first_own=9)
        host.validate(row, 0, A)
        values = wire.unpack(row)
        self.assertTrue(all(values[i-8] is None for i in holes if i >= 8))
        changed = deepcopy(row)
        flip(changed, 2, 9, 16)
        with self.assertRaisesRegex(ValueError, 'reserva propia'):
            wire.unpack(changed)
        for i in holes[1:]:
            j, h = divmod(i-8, 2)
            for offset, bit in ((8+28*h, 1), (8+28*h+1, 128), (8+28*h+27, 128),
                                (65+h, 1), (65+h, 16), (67, 16 << h)):
                changed = deepcopy(row)
                flip(changed, j, offset, bit)
                with self.subTest(i=i, offset=offset), self.assertRaises(ValueError):
                    wire.unpack(changed)

    def test_gap(self):
        """Tambien los recortes de calibracion y las iteraciones tardias cuentan por clase."""
        row = synthetic(calibration={i: 257+i for i in range(8)})
        host.validate(row, 0, A)
        for j in (*range(17), 47):
            changed = deepcopy(row)
            flip(changed, j, 64, 1)
            with self.subTest(j=j), self.assertRaises(ValueError):
                wire.unpack(changed)
            changed = deepcopy(row)
            flip(changed, j, 67, 1)
            with self.subTest(j=j), self.assertRaises(ValueError):
                wire.unpack(changed)
        for a, b in (('i1', 'i2'), ('i5', 'i7'), ('x', 'g'), ('cb', 'cr'), ('cb', 'cx'),
                     ('ub', 'ur'), ('az', 'xz'), ('ac', 'xc'), ('ap', 'xp'), ('ae', 'xe')):
            changed = deepcopy(row)
            changed['gap'][a] += 1
            changed['gap'][b] -= 1
            with self.subTest(a=a), self.assertRaisesRegex(ValueError, 'GAP'):
                wire.unpack(changed)
        changed = deepcopy(row)
        change(changed, 8, 35, 3)
        change(changed, 9, 35, 4)
        with self.assertRaisesRegex(ValueError, 'SMT'):
            wire.unpack(changed)
        for i, off in ((8, 8), (9, 4)):
            changed = deepcopy(row)
            position(changed, i, off, struct.pack('<H', 7))
            host.validate(changed, 0, A)
            position(changed, i, 12-off, struct.pack('<H', 7))
            with self.assertRaisesRegex(ValueError, 'GAP'):
                wire.unpack(changed)

    def test_numeric(self):
        """Repite los bordes de concentracion, proyeccion, cola, transiciones y escala."""
        for off, values in ((16, (float('inf'), 0., -0., -1., float('nan'))),
                            (20, (float('-inf'), 0., -0., -1., float('nan'))),
                            (24, (float('nan'), -0., 32.01, float('inf')))):
            for v in values:
                row = deepcopy(self.row)
                position(row, 8, off, struct.pack('<f', v))
                with self.subTest(off=off, value=v), self.assertRaises(ValueError):
                    wire.unpack(row)
        for off, value in ((12, 311), (12, 10001), (14, 557), (14, -557), (2, 510),
                           (6, 512), (10, 6), (10, 2), (4, 385), (8, 385)):
            row = deepcopy(self.row)
            position(row, 8, off, struct.pack('<h', value))
            with self.subTest(off=off, value=value), self.assertRaises(ValueError):
                wire.unpack(row)
        for value in (312, 10000):
            row = deepcopy(self.row)
            position(row, 8, 12, struct.pack('<H', value))
            wire.unpack(row)
        flip(row, 0, 9, 1)
        with self.assertRaisesRegex(ValueError, 'concentracion'):
            wire.unpack(row)
        row = deepcopy(self.row)
        flip(row, 0, 8, 16)
        with self.assertRaisesRegex(ValueError, 'R sin definir'):
            wire.unpack(row)
        position(row, 8, 24, bytes(4))
        self.assertIsNone(wire.unpack(row)[0].r)

    def test_k_and_sentinel(self):
        """Las 92 longitudes del turbo y la cota estricta se prueban aun en calibracion."""
        for k in (*range(40, 513, 8), *range(528, 1025, 16)):
            self.assertEqual(wire.check_capacity(self.row['qual'][0] | {'k': k}, 0), (512, 32))
        for k in (24, 32, 81, 520, 1032):
            for i in (0, 10):
                row = deepcopy(self.row)
                change(row, i, 13, k)
                with self.assertRaisesRegex(ValueError, 'K o E'):
                    wire.unpack(row)
        for nr in (38, 39):
            q = dict(rb=0, nr=nr, cfi=1, k=40, n0=128*nr-288, n1=144*nr)
            if nr == 38:
                wire.check_capacity(q, 0)
            else:
                with self.assertRaisesRegex(ValueError, 'centinela'):
                    wire.check_capacity(q, 0)


class ProgramTests(unittest.TestCase):
    """Calendario, seguimiento, mascaras y vetos independientes de los resultados."""

    @classmethod
    def setUpClass(cls):
        cls.row = synthetic()

    def test_grid(self):
        """Se reconstruyen todos los intervalos sin truncar la duracion de 64 bits."""
        self.assertEqual(self.row['dual']['total'], 2832000000)
        self.assertEqual(self.row['grid']['skips'], 487)
        low, high = host.grid_period(self.row['ph'])
        self.assertEqual((low, high), (4800000-Fraction(1, 590), 4800000+Fraction(1, 590)))
        for period in (Fraction(479998239, 100), Fraction(4800001, 1), Fraction(48000001, 10)):
            row = synthetic(period=period, offsets={i: 4700-i % 13 for i in ALL})
            host.validate(row, 0, A)
            lower, upper = host.grid_period(row['ph'])
            self.assertLess(lower, period)
            self.assertLess(period, upper)
        for i in (1, 7, 8, 9, 103):
            for step in (1, 6 if i < 8 else 2, 10):
                with self.subTest(i=i, step=step), self.assertRaises(ValueError):
                    host.validate(synthetic(steps={i: step}, times={i: 4800000*step}), 0, A)
            for ticks in (1, 4800000*(2 if i < 8 else 6)+2400000,
                          4800000*(2 if i < 8 else 6)-2400000):
                with self.assertRaisesRegex(ValueError, 'ambiguo'):
                    host.validate(synthetic(times={i: ticks}), 0, A)
        for key in ('total', 'one', 'two', 'later', 'count', 'min', 'max', 'above'):
            row = deepcopy(self.row)
            row['dual'][key] += 1
            with self.assertRaisesRegex(ValueError, 'DUAL'):
                host.validate(row, 0, A)

    def test_open_limits(self):
        """Limites que se tocan y un desplazamiento interno invisible desde el origen."""
        # Dos transiciones de dos pasos. Con diferencia dos sus intervalos solo se tocan.
        with self.assertRaisesRegex(ValueError, 'rejilla'):
            host.validate(synthetic(times={1: 9599999, 2: 9600001}), 0, A)
        # Cada limite local contiene el periodo nominal mas una desviacion positiva minima.
        # En dos ventanas largas la suma de las desviaciones ya no lo permite.
        row = synthetic(times={i: 28800001 for i in range(12, 60)})
        with self.assertRaisesRegex(ValueError, 'rejilla'):
            host.validate(row, 0, A)
        row = deepcopy(self.row)
        change(row, 60, 6, row['ph'][60]['offset']+1)
        with self.assertRaisesRegex(ValueError, 'rejilla'):
            host.validate(row, 0, A)

    def test_rollovers(self):
        """Los conteos de giro identifican desacuerdo sin suponer igualdad entre tramas."""
        for mode in range(2):
            for initial in (0, 800, 1008):
                row = synthetic(mode, sfn=initial, accepted=ALL)
                host.validate(row, mode, A)
                self.assertGreater(row['hyp']['h6'], 0)
                self.assertEqual(row['hyp']['h6']+row['hyp']['h8'], 103)
                self.assertEqual((initial+1180)//1024, 2 if initial == 1008 else 1)
        for k in ('uncertain', 'h4', 'h5', 'h7', 'h9', 'h2', 'h6', 'h8'):
            row = deepcopy(self.row)
            row['hyp'][k] += 1
            with self.subTest(k=k), self.assertRaises(ValueError):
                host.validate(row, 0, A)
        row = synthetic(accepted=ALL)
        row['hyp'].update(h2=103, h8=103, h3=0, h6=0)
        with self.assertRaisesRegex(ValueError, 'giro SFN'):
            host.validate(row, 0, A)
        row['hyp'].update(present=0, h0=103, h2=0, h8=0)
        host.validate(row, 0, A)

    def test_join_and_absence(self):
        """Ni una posicion sin asignacion escapa al plan de fase RV y paridad."""
        for i in (0, 7, 8, 9, 103):
            row = synthetic(grants=set(ALL)-{i})
            host.validate(row, 0, A)
            for field, val in ((4, -1), (4, 4-i % 2*4), (5, 0), (5, 3)):
                changed = deepcopy(row)
                change(changed, i, field, val)
                with self.subTest(i=i, field=field), self.assertRaisesRegex(ValueError, 'fase o RV'):
                    host.validate(changed, 0, A)
            if i >= 8:
                flags = base64.b64decode(row['transport']['packets'][i])
                change(row, i, 43, span_wire.BODY.unpack(flags[:101])[43] ^ 4)
                with self.assertRaisesRegex(ValueError, 'SPAN'):
                    host.validate(row, 0, A)
        for i, mask in ((0, 1), (1, 2), (7, 2), (8, 1), (9, 2), (103, 1), (103, 4), (103, 8)):
            row = deepcopy(self.row)
            raw = base64.b64decode(row['transport']['packets'][i])
            change(row, i, 9, span_wire.BODY.unpack(raw[:101])[9] ^ mask)
            with self.subTest(i=i, mask=mask), self.assertRaises(ValueError):
                host.validate(row, 0, A)
        row = deepcopy(self.row)
        change(row, 1, 13, 88)
        with self.assertRaisesRegex(ValueError, 'suma'):
            host.validate(row, 0, A)

    def test_filters(self):
        """Mantiene la puerta de sondeos, el reloj y los vetos de GAIN."""
        for group, field in (('si', 'sib1'), ('full', 'status1'), ('full', 'cmp'), ('gap', 'ub'),
                             ('mask', 'm1_1'), ('mask', 'a22'), ('observer', 'format'),
                             ('transport', 'damaged'), ('pool', 'got'), ('bank', 'bad'),
                             ('grid', 'mhz'), ('dual', 'busy'), ('sched', 'errors'), ('batch', 'd6')):
            row = deepcopy(self.row)
            row[group][field] += 1
            with self.subTest(group=group, field=field), self.assertRaises(ValueError):
                host.validate(row, 0, A)
        for name in (A, B):
            for index in range(2):
                row = synthetic(index, name)
                row['probe'][0]['alt'] = 249999
                host.validate(row, index, name)
                row['probe'][0]['alt'] += 1
                with self.assertRaisesRegex(ValueError, 'PROBE'):
                    host.validate(row, index, name)
                row['probe'] = synthetic(index, A if name == B else B)['probe']
                with self.assertRaisesRegex(ValueError, 'PROBE'):
                    host.validate(row, index, name)

    def test_minimum_cells(self):
        """Una identidad y un contraste en cada celda bastan aunque no haya aciertos."""
        for name in (A, B):
            for index in range(2):
                cells = {}
                for i in range(8, 104):
                    k = (control(i), is_w(i, int(PLAN[name][index])), i % 2, self.row['span'][i]['parity'])
                    cells.setdefault(k, i)
                self.assertEqual(len(cells), 16)
                few = set(cells.values())
                row = synthetic(index, name, grants=few, accepted=(), second=())
                counts = host.validate(row, index, name)
                self.assertEqual((counts['identidades'], counts['comparaciones']), (8, 8))
                for i in (min(few), min(j for j in few if not control(j))):
                    row = synthetic(index, name, grants=few-{i}, accepted=(), second=())
                    with self.assertRaisesRegex(ValueError, 'cobertura'):
                        host.validate(row, index, name)


class SeriesTests(unittest.TestCase):
    """Admisiones, reservas de prefijos, denominadores fijos y dictamen sin seleccion."""

    @classmethod
    def setUpClass(cls):
        cls.files = documents()

    def report(self, files, name):
        """Captura las razones de cada veto y las tasas publicadas por la CLI."""
        with in_memory(files), redirect_stdout(StringIO()) as output:
            passed = metrics.report(name)
        self.output = output.getvalue()
        return passed

    def test_history(self):
        """Ambas rondas cuentan incluso en una sesion historica vetada o reconstruida."""
        files = deepcopy(self.files)
        last = files['gaincheck.json']['sessions'][-1]
        last['status'] = 'veto'
        packets = last['transport']['packets']
        packets.pop(105)
        packets.pop(0)
        with in_memory(files):
            seen = metrics.history(CONTROL)
            self.assertEqual({k: len(v) for k, v in seen.items()}, {96: 70, 104: 20})
            for name in set(files)-set(PLAN):
                original = files.pop(name)
                with self.subTest(name=name), self.assertRaises(FileNotFoundError):
                    metrics.history(CONTROL)
                files[name] = original
            packets.pop(103)
            with self.assertRaisesRegex(ValueError, 'incompleto'):
                metrics.history(CONTROL)
        files = deepcopy(self.files)
        rows = files['gaincheck.json']['sessions']
        rows[-1] = rows[0]
        with in_memory(files), self.assertRaisesRegex(ValueError, 'repetido'):
            metrics.history(CONTROL)
        rows.pop()
        with in_memory(files), self.assertRaisesRegex(ValueError, 'incompleto'):
            metrics.history(CONTROL)

    def test_replay(self):
        """Una sola ronda historica o un prefijo de otra sesion impide repetirla."""
        for name, size in (('spancheck.json', 96), ('confirm.json', 96), ('confirmhold.json', 104),
                           ('solocheck.json', 104), ('angle_b.json', 104), ('gaincheck.json', 104)):
            files = deepcopy(self.files)
            prior = files[name]['sessions'][-1]
            row = files[CONTROL]['sessions'][0]
            prior['status'] = 'fallo'
            prior['transport']['packets'] = row['transport']['packets'][104:104+size]
            change(row, 103, 6, 92)
            with self.subTest(name=name), in_memory(files):
                self.assertIn('ya utilizado', metrics.read_series(CONTROL)[1][0])
                with self.assertRaisesRegex(ValueError, 'control tecnico'):
                    metrics.check_control(A)
        for first, second, i, k in ((CONTROL, A, 0, 0), (CONTROL, B, 0, 2), (A, B, 2, 0),
                                    (A, A, 0, 2), (B, B, 1, 3)):
            files = deepcopy(self.files)
            original = files[first]['sessions'][i]
            current = deepcopy(original)
            current['index'] = k+1
            change(current, 103, 6, 71)
            files[second]['sessions'][k] = current
            if first == A and second == B:
                original['status'] = 'fallo'
                original['transport']['packets'] = original['transport']['packets'][104:200]
            with self.subTest(first=first, second=second), in_memory(files):
                self.assertEqual(metrics.read_series(second)[1], {k: 'barrido Y1 ya utilizado'})
                if second == B:
                    self.assertFalse(metrics.evaluate(B)[1])

    def test_metadata(self):
        """La misma imagen, esquemas y campos unicos se exigen en los tres documentos."""
        for changes in ({'order': '2332'}, {'sessions': {}}, {'sessions': [None]*5}, {'extra': 0}):
            with in_memory(self.files | {A: self.files[A] | changes}), self.assertRaises(ValueError):
                metrics.read_series(A)
        with in_memory(self.files | {A: '{"order":"2323","order":"2323"}'}), \
                self.assertRaisesRegex(ValueError, 'duplicado'):
            metrics.read_series(A)
        for name in PLAN:
            files = self.files | {name: self.files[name] | {'sha256': '0'*64}}
            with self.subTest(name=name), in_memory(files), self.assertRaisesRegex(ValueError, 'SHA256'):
                metrics.evaluate(B)
        with in_memory(self.files), self.assertRaisesRegex(ValueError, 'desconocido'):
            metrics.read_series('otro.json')
        with self.assertRaisesRegex(ValueError, 'twin_b'):
            metrics.evaluate(A)

    def test_control(self):
        """El control no exige ningun acierto, pero si toda la cobertura y la rejilla."""
        files = deepcopy(self.files)
        files[CONTROL]['sessions'] = [synthetic(i, CONTROL, accepted=(), second=()) for i in range(2)]
        self.assertTrue(self.report(files, CONTROL))
        for text in ('Y1 416/416', 'T1 192/192', 'SF5 208/208', 'SF6 208/208', 'PROBE 8/8',
                     '206/206', '14/14', '2/2', '190/190', 'Control tecnico TWIN PASS',
                     'Total 11 0 10 0 01 0 00 160', 'perdida N/D (0/0)', '96/286'):
            self.assertIn(text, self.output)
        self.assertTrue(self.report(files, A))
        self.assertTrue(self.report(files, B))
        files[CONTROL]['sessions'][0] = synthetic(0, CONTROL, times={8: 28800002})
        self.assertFalse(self.report(files, CONTROL))
        for name in SERIES:
            with self.assertRaisesRegex(ValueError, 'control tecnico'):
                self.report(files, name)

    def test_reports(self):
        """La inconsistencia de signo no altera el codigo de admision tecnica."""
        self.assertTrue(self.report(self.files, A))
        self.assertIn('B sigue previsto', self.output)
        self.assertTrue(self.report(self.files, B))
        for text in ('T1 768/768', 'Y1 1664/1664', 'SF5 832/832', 'SF6 832/832', 'PROBE 32/32',
                     'pares 384/384', '56/56', '8/8', '760/760', '824/824', 'Integridad TWIN PASS 8/8',
                     'Total comparables 640/640', 'identidades 128/128', 'Direccion inconsistente',
                     'modo 2', 'modo 3', 'fase 0', 'fase 6', 'orden UW', 'orden WU',
                     'twin_a.json modo 2', 'twin_b.json modo 3', '67/640', 'ni seleccion'):
            self.assertIn(text, self.output)

    def test_vetoes(self):
        """Sin estado fiable no se imputa fallo. A vetada sigue permitiendo abrir B."""
        files = deepcopy(self.files)
        rows = files[A]['sessions']
        edit(rows[0], 1, 65, bytes([0xa3]))
        rows[0]['twin']['err'] = 1
        rows[1] = {}
        rows[2] = synthetic(2, A, grants=set(ALL)-{11})
        rows.pop()
        self.assertFalse(self.report(files, A))
        self.assertFalse(self.report(files, B))
        for text in ('sesion 4 modo 3 inv 1 FAIL sin iniciar', 'Integridad TWIN FAIL 5/8',
                     'twin_b.json sesion 4 modo 3 inv 0 integridad PASS',
                     'Direccion y magnitud sin evaluar', "10: 'tecnico'", 'Total comparables 399/640',
                     'ausente 1 tecnico 1 veto 0 excluida 79 sin_verificar 160',
                     '0/80 sin estimar', 'fuera de admision interior'):
            self.assertIn(text, self.output)
        with in_memory(files):
            self.assertEqual(metrics.read_series(B)[1], {})
        files.pop(A)
        with self.assertRaises(FileNotFoundError):
            self.report(files, B)

    def test_outcome_counts(self):
        """La clasificacion directa sigue U W incluso cuando la primaria es W."""
        for name in SERIES:
            for i, inv in enumerate(map(int, PLAN[name])):
                for role in ('U', 'W'):
                    primary = [k for k in range(8, 104) if is_w(k, inv) == (role == 'W')]
                    row = synthetic(i, name, accepted=primary, second=set(ALL)-set(primary))
                    host.validate(row, i, name)
                    counts = metrics.tally(metrics.positions(name, i, row, None))
                    self.assertEqual(counts[role], 80)
                    self.assertEqual(counts['01' if role == 'W' else '10'], 80)
                    self.assertEqual(counts['saldo'], 80 if role == 'W' else -80)
                    self.assertEqual(counts['id_identica'], 16)
                    self.assertEqual(counts['comparables'], 80)
                    self.assertEqual((counts['z_plus'], counts['z_minus']), (320, 80))

    @classmethod
    def population(cls, deltas):
        """Distribuye ventajas de prueba en las cuatro fases y ambos ordenes."""
        result = []
        for number, d in enumerate(deltas):
            name, i = SERIES[number//4], number % 4
            row = cls.files[name]['sessions'][i]
            assigned = metrics.positions(name, i, row, None)
            left = abs(d)
            for r in assigned:
                if not r.identity:
                    status = ('01' if d > 0 else '10') if left else '00'
                    r = r._replace(status=status)
                    left = max(0, left-1)
                result.append(r)
        return result

    def test_sign_and_magnitude(self):
        """Las fronteras cinco de ocho y 67 de 640 se prueban por separado en ambos sentidos."""
        for direction in (1, -1):
            for deltas, expected, magnitude in (((14, 13, 13, 0, 13, 13, 0, 0), 1, False),
                                                 ((15, 13, 13, 0, 13, 13, 0, 0), 1, True),
                                                 ((17, 17, 0, 0, 17, 16, 0, 0), 0, True),
                                                 ((16, 16, 16, 16, 3, 0, 0, 0), 0, True),
                                                 ((16, 16, 16, 16, 5, 1, 0, -2), 0, True),
                                                 ((4, 4, 4, 4, 4, 4, -1, -1), 1, False),
                                                 ((0,)*8, 0, False)):
                signed = tuple(d*direction for d in deltas)
                rows = self.population(signed)
                sign, mag, balances = metrics.direction(rows)
                self.assertEqual((sign, mag), (expected*direction, magnitude))
                self.assertEqual(balances['reinicios'], signed)
        rows = self.population([80]*8)
        for field, values in (('order', ('UW', 'WU')), ('phase', (0, 2, 4, 6))):
            for key in values:
                modified = [r._replace(status='00') if not r.identity and getattr(r, field) == key else r
                            for r in rows]
                self.assertEqual(metrics.direction(modified)[:2], (0, True))
        with self.assertRaisesRegex(ValueError, 'cobertura'):
            metrics.direction(rows[1:])

    def test_entry(self):
        """Ejecuta el camino FOLLOW y ambos comandos sin conectar un puerto del sistema."""
        class Stream(base.SyntheticStream):
            def write(self, data):
                """Conserva en memoria el unico comando de esta sesion."""
                self.command = data
                return super().write(data)

        def state():
            return (fine_host.ORDER, fine_host.INVERSE, reusehold_host.INVERSE, hold_host.validate_join,
                    phase_host.schedule, phase_host.session, phase_host.report)

        original = state()
        streams = {name: [b'\r\n'.join(records(i, name))+b'\r\n' for i in range(len(inv))]
                   for name, inv in PLAN.items()}

        def simulate(port, image, name, order):
            self.assertEqual(order, host.OUTPUTS[name])
            self.assertEqual(state()[:4], (order, PLAN[name], PLAN[name], host.validate_join))
            self.assertEqual(phase_host.schedule(3), [1]*104)
            for i, mode in enumerate(order):
                row = dict(index=i+1, mode=int(mode), status='started', trace=[], ph=[])
                with Stream(streams[name][i]) as stream, patch.object(phase_host, 'time', clock()):
                    phase_host.session(stream, row, base.cd)
                    prefix = b'inv ' if int(PLAN[name][i]) else b''
                    self.assertEqual(stream.command, prefix+b'phase'+mode.encode()+b' fast mib 2165000 6 AB\n')
                    self.assertEqual(row, self.files[name]['sessions'][i])
                    self.assertEqual(state()[:4], (order, PLAN[name], PLAN[name], host.validate_join))
            return 0

        files = self.files.copy()
        with in_memory(files), patch.object(phase_host, 'run', side_effect=simulate) as run:
            for name in PLAN:
                args = ['OFFLINE', host.IMAGE, name]
                with self.assertRaisesRegex(ValueError, 'sustituir'):
                    host.main(args)
                saved = files.pop(name)
                self.assertEqual(host.main(args), 0)
                files[name] = saved
                self.assertEqual(state(), original)
            for image, name in (('otra.bin', CONTROL), ('otra/twin.bin', CONTROL), (host.IMAGE, 'otro.json')):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, name])
            files.pop(B)
            files[CONTROL] = self.files[CONTROL] | {'sha256': '0'*64}
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['OFFLINE', host.IMAGE, B])
            self.assertEqual(run.call_count, 3)
            files[CONTROL] = self.files[CONTROL]
            run.side_effect = RuntimeError('interrupcion simulada')
            with self.assertRaisesRegex(RuntimeError, 'interrupcion'):
                host.main(['OFFLINE', host.IMAGE, B])
            self.assertEqual(state(), original)
        row = deepcopy(self.files[B]['sessions'][0])
        row['probe'][0]['alt'] = 250000
        with self.assertRaisesRegex(ValueError, 'PROBE'):
            host.validate(row, 0, B)
        self.assertEqual(state(), original)
        self.assertIs(hold_host.validate_join, host.original_join)

    def test_empty_suite(self):
        """La autoprueba no admite una bateria sin casos."""
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                metrics.self_test()


if __name__ == '__main__':
    unittest.main()
