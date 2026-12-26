# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de GAIN sobre bytes y documentos sinteticos sin abrir dispositivos."""
import base64
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
from itertools import count
from pathlib import Path
import struct
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

import angle_reader_test as angle
from angle_reader_test import in_memory
import balance_reader_test as base
import confirmhold_reader_test as old
import fine_host
import gain_host as host
from gain_host import CONTROL, SERIES
import gain_metrics as metrics
import gain_wire as wire
import phase_host
import reusehold_host
from solo_reader_test import DIGEST, body, records as previous
import span_wire
from truth_metrics import LIMIT

A, B = SERIES
PLAN = {CONTROL: '00', A: '0011', B: '1100'}
END = b'G1END count=48 err=0'
SAMPLE = (2, 3, 5, 1, 4, 8000, -333, 1.25, 2.0, 0.5)


def is_w(pair, inv):
    """La secuencia explicita es independiente de la funcion de asignacion del lector."""
    return ('UWWU', 'WUUW')[inv][pair % 4] == 'W'


def link(y1, j):
    """Concatena los cuerpos de una vez y usa los dos de calibracion solo al principio."""
    start = 8 + 2*j
    order = [start, start+1, start+104, start+105]
    if j < 16:
        order.extend((j//2, 104+j//2))
    return zlib.crc32(b''.join(y1[pos][:101] for pos in order))


def records(index=0, name=A, *, calibration=None, **kwargs):
    """Adapta el guion continuo al orden real de PROBE y a la rama que entrega los ceros."""
    inv, mode = int(PLAN[name][index]), index % 2
    kwargs.setdefault('salt', 40 + 10*list(PLAN).index(name))
    lines = [v for v in previous(index, **kwargs) if not v.startswith(b'SO1')]
    first = next(k for k, line in enumerate(lines) if line.startswith(b'Y1 '))
    counts = Counter()
    cal = bytearray(16)
    readings = []
    for pos in range(208):
        i = pos % 104
        fields = list(span_wire.BODY.unpack(base64.b64decode(lines[first+pos][3:])[:101]))
        grant = bool(fields[2] & 16)
        if i < 8:
            zero, clip = 0, (calibration or {}).get(i, 0) if grant else 0
            cal[2*i:2*i+2] = clip.to_bytes(2, 'little')
        else:
            w = is_w((i-8)//2, inv)
            flags = int(w) + (2 + 4*int(w) + 16 if grant else 0)
            if pos < 104:
                readings.append(struct.pack('<7Hh3f', flags, *(SAMPLE if grant else [0]*10)))
            zero, clip = ((5, 1) if w else (2, 3)) if grant else (0, 0)
        fields[35] = zero
        lines[first+pos] = b'Y1 ' + body(span_wire.BODY.pack(*fields))
        if pos < 104:
            side = 'a' if fields[2] & 32 else 'x'
            counts[side+'z'] += zero
            counts[side+'c'] += clip
            counts['cb' if side == 'a' else 'cx'] += int(clip > 0)
    for k, line in enumerate(lines):
        if not line.startswith((b'PROBE ', b'MIB ', b'GAP ')):
            continue
        tag, *tokens = line.decode('ascii').split()
        values = {key: int(v) for key, v in (entry.split('=') for entry in tokens)}
        initial = inv ^ mode
        if tag == 'PROBE':
            bank = values['i']
            values.update(sf=5*(initial ^ bank), step=2*(bank+1)+(initial ^ bank))
        elif tag == 'MIB':
            values.update(age_ms=5*(2+initial), probe2_ms=5*(5-initial))
        else:
            values.update(counts)
        lines[k] = base.line(tag, list(values), **values)
    y1 = [base64.b64decode(line[3:]) for line in lines if line.startswith(b'Y1 ')]
    packets = []
    for version in (1, 129):
        for j in range(48):
            raw = bytes((version, j, mode+2, inv)) + link(y1, j).to_bytes(4, 'little')
            raw += readings[2*j] + readings[2*j+1] + bytes([cal[j] if j < 16 else 0])
            packets.append(b'G1 ' + body(raw))
    return [*lines[:first], *packets, END, *lines[first:]]


def replay(lines, index=0, name=A):
    """Entrega bytes fragmentados y usa la inversion planificada desde el arranque."""
    row = dict(mode=2 + index % 2, inv=int(PLAN[name][index]), index=index+1,
               trace=[], ph=[], status='started')
    clock = SimpleNamespace(monotonic=count(time.monotonic(), 0.1).__next__, sleep=lambda n: None)
    with host.configure(name), base.SyntheticStream(b'\r\n'.join(lines) + b'\r\n') as stream, \
            patch.object(phase_host, 'time', clock):
        source = fine_host.InversePort(stream) if row['inv'] else stream
        phase_host.session(source, row, host.GainRecords(base.cd, row))
    return row


def synthetic(index=0, name=A, **kwargs):
    """Cada llamada representa un reinicio del plan fijo sin acceso a archivos."""
    return replay(records(index, name, **kwargs), index, name)


def edit(row, j, offset, data, turns=(0, 1)):
    """Mantiene el CRC exterior correcto para alcanzar las comprobaciones semanticas."""
    packets = row['gain']['packets']
    for turn in turns:
        pos = j + 48*turn
        raw = bytearray(base64.b64decode(packets[pos])[:-4])
        raw[offset:offset+len(data)] = data
        packets[pos] = body(raw).decode('ascii')


def position(row, i, offset, data, turns=(0, 1)):
    """Ubica un entero o un flotante dentro de la primera o segunda fila G1."""
    j, half = divmod(i-8, 2)
    edit(row, j, 8 + half*28 + offset, data, turns)


def change(row, i, field, value):
    """Recalcula los enlaces afectados por un cambio simultaneo en las dos rondas Y1."""
    old.change(row, i, field, value)
    y1 = [base64.b64decode(p) for p in row['transport']['packets']]
    for j in ((2*i, 2*i+1) if i < 8 else ((i-8)//2,)):
        edit(row, j, 4, link(y1, j).to_bytes(4, 'little'))


def documents():
    """Todos los antecedentes, la imagen y los registros de prueba viven en memoria."""
    files = angle.documents()
    for name, inv in PLAN.items():
        rows = [synthetic(i, name) for i in range(len(inv))]
        files[name] = dict(order='23'*(len(inv)//2), sha256=DIGEST, sessions=rows)
    return files


class WireTests(unittest.TestCase):
    """Veta anomalias de formato y vinculo antes de interpretar los contadores."""

    @classmethod
    def setUpClass(cls):
        cls.row = synthetic()

    def test_plans(self):
        """Comprueba ambos modos, sus inversiones y la paridad de cada pareja individual."""
        self.assertEqual(host.INVERSIONS, PLAN)
        for name, bits in PLAN.items():
            for index, inv in enumerate(map(int, bits)):
                row = synthetic(index, name)
                before = deepcopy(row)
                stats = host.validate(row, index, name)
                self.assertEqual(stats, Counter(Y1=208, G1=96, SF5=104, SF6=104, PROBE=4,
                                                pares=48, completas=84, ausentes=12))
                self.assertEqual(row, before)
                self.assertEqual([p['sf'] for p in row['probe']],
                                 [5*(inv ^ (index % 2) ^ bank) for bank in (0, 0, 1, 1)])
                values = wire.admitted(row)
                self.assertEqual(len(values), 96)
                for k, x in enumerate(values):
                    if k % 8 == 6:
                        self.assertIsNone(x)
                    else:
                        self.assertEqual(x.weighted, is_w(k//2, inv))
                        self.assertEqual(x[1:], SAMPLE)
                        self.assertEqual(x.z_minus, 1)
                if name != CONTROL:
                    with self.assertRaisesRegex(ValueError, 'inversion'):
                        host.validate(row, index, B if name == A else A)
        for index in (True, -1, 1, 4):
            with self.assertRaises(ValueError):
                host.validate(self.row, index, A)

    def test_envelope(self):
        """Ni una etiqueta de otra serie ni una linea desplazada pueden cerrar G1."""
        lines = records()
        end = lines.index(END)
        first = end-96
        for pos, replacement in ((first, b' '+lines[first]), (first, lines[first]+b' '),
                                 (first, lines[first][:-1]+b'='), (first, lines[first][:-1]+b'\xff'),
                                 (end, END+b'\r'), (end, END+b' err=0'), (end, b'G1END count=048 err=0')):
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
        """Un cierre de error conserva Y1 para diagnostico pero veta la seleccion."""
        for closure in (b'G1END count=47 err=0', b'G1END count=48 err=1'):
            lines = records()
            lines[lines.index(END)] = closure
            row = replay(lines)
            self.assertEqual(len(row['transport']['packets']), 208)
            with self.assertRaisesRegex(ValueError, 'G1END'):
                host.validate(row, 0, A)
        for fields in ({'err': False}, {'count': 48.0}, {'count': 0}, {'extra': []}, {'packets': None}):
            row = deepcopy(self.row)
            row['gain'].update(fields)
            with self.assertRaises(ValueError):
                host.validate(row, 0, A)
        for key in ('angle', 'solo', 'truth', 'closure', 'boundary', 'otra'):
            with self.assertRaises(ValueError):
                host.validate(self.row | {key: {}}, 0, A)

    def test_rounds(self):
        """Fuerza el control exterior en todos los paquetes y muta ambas cabeceras."""
        row = deepcopy(self.row)
        packets = row['gain']['packets']
        for pos in range(96):
            original = packets[pos]
            raw = bytearray(base64.b64decode(original))
            raw[-1] ^= 1
            packets[pos] = base64.b64encode(raw).decode('ascii')
            with self.subTest(pos=pos), self.assertRaisesRegex(ValueError, 'CRC G1'):
                wire.unpack(row)
            packets[pos] = original
        for pos in (0, 47, 48, 95):
            original = packets[pos]
            for byte in (0, 1, 2, 3, 4):
                raw = bytearray(base64.b64decode(original)[:-4])
                raw[byte] ^= 1
                packets[pos] = body(raw).decode('ascii')
                with self.subTest(pos=pos, byte=byte), self.assertRaises(ValueError):
                    wire.unpack(row)
            for invalid in ('', original+'=', original[1:]+' ', original[:-1]+'=', '!'*92, None):
                packets[pos] = invalid
                with self.assertRaises(ValueError):
                    wire.unpack(row)
            packets[pos] = original
        for a, b in ((0, 1), (47, 48), (94, 95)):
            packets[a], packets[b] = packets[b], packets[a]
            with self.assertRaises(ValueError):
                wire.unpack(row)
            packets[a], packets[b] = packets[b], packets[a]
        position(row, 103, 14, struct.pack('<h', 333), (1,))
        with self.assertRaisesRegex(ValueError, 'copias G1'):
            wire.unpack(row)

    def test_link(self):
        """Incluso el primer y ultimo cuerpo de calibracion enlazan dos parejas cada uno."""
        for i in (*range(8), 8, 9, 39, 40, 102, 103):
            row = deepcopy(self.row)
            old.change(row, i, 6, 31)
            with self.assertRaisesRegex(ValueError, 'enlace G1'):
                host.validate(row, 0, A)
            if i < 8:
                y1 = [base64.b64decode(p) for p in row['transport']['packets']]
                edit(row, 2*i, 4, link(y1, 2*i).to_bytes(4, 'little'))
                with self.assertRaisesRegex(ValueError, 'enlace G1'):
                    host.validate(row, 0, A)
        y1 = [base64.b64decode(p) for p in self.row['transport']['packets']]
        for order, length in (((8, 9, 112, 113, 0, 104), 105), ((8, 9, 112, 113), 101),
                              ((8, 112, 9, 113, 0, 104), 101), ((8, 9, 112, 113, 104, 0), 101)):
            row = deepcopy(self.row)
            crc = zlib.crc32(b''.join(y1[i][:length] for i in order))
            edit(row, 0, 4, crc.to_bytes(4, 'little'))
            with self.assertRaisesRegex(ValueError, 'enlace G1'):
                wire.unpack(row)
        for pos in (0, 8, 103, 104, 112, 207):
            row = deepcopy(self.row)
            row['transport']['packets'].pop(pos)
            with self.assertRaises(ValueError):
                wire.admitted(row)

    def test_absent_and_flags(self):
        """Una ausencia conserva solo el plan, incluido el signo binario de cada cero."""
        for grants in ((), (8,), (9,), (8, 9), range(104)):
            row = synthetic(grants=grants, accepted=())
            host.validate(row, 0, A)
            self.assertEqual(tuple(x is not None for x in wire.admitted(row)),
                             tuple(i in grants for i in range(8, 104)))
        empty = synthetic(grants=(), accepted=())
        for i in (8, 10, 103):
            for offset in range(28):
                row = deepcopy(empty)
                position(row, i, offset, bytes([128]))
                with self.subTest(i=i, offset=offset), self.assertRaisesRegex(ValueError, 'sin asignacion'):
                    wire.unpack(row)
        for i, start in ((8, 18), (11, 23), (103, 18)):
            for bit in (0, 1, 2, 3, *range(9, 16)):
                row = deepcopy(self.row)
                position(row, i, 0, struct.pack('<H', start ^ (1 << bit)))
                with self.subTest(i=i, bit=bit), self.assertRaisesRegex(ValueError, 'presencia'):
                    wire.unpack(row)

    def test_numeric(self):
        """C se valida en enteros y R depende solo de su bandera y de la varianza original."""
        row = deepcopy(self.row)
        for flags, low, high in ((18, 312, 10000), (274, 312, 9688)):
            position(row, 8, 0, struct.pack('<H', flags))
            for c in (low, high):
                position(row, 8, 12, struct.pack('<H', c))
                self.assertEqual(wire.unpack(row)[0].c, c)
            for c in (low-1, high+1):
                position(row, 8, 12, struct.pack('<H', c))
                with self.assertRaisesRegex(ValueError, 'concentracion'):
                    wire.unpack(row)
        row = deepcopy(self.row)
        for off in (16, 20, 24):
            for value in (float('inf'), float('-inf'), float('nan'), -0.001, -0.0,
                          32.00001 if off == 24 else 0.0):
                row = deepcopy(self.row)
                position(row, 9, off, struct.pack('<f', value))
                with self.subTest(off=off, v=value), self.assertRaises(ValueError):
                    wire.unpack(row)
        for r in (0., 32.):
            position(row, 9, 24, struct.pack('<f', r))
            self.assertEqual(wire.unpack(row)[1].r, r)
        position(row, 9, 0, struct.pack('<H', 2))
        for r in (1., -0.0):
            position(row, 9, 24, struct.pack('<f', r))
            with self.assertRaisesRegex(ValueError, 'R sin definir'):
                wire.unpack(row)
        position(row, 9, 24, bytes(4))
        self.assertIsNone(wire.unpack(row)[1].r)
        self.assertGreater(row['span'][9]['d11b'], 0)
        change(row, 8, 42, 0)
        self.assertEqual(wire.admitted(row)[0].r, 0.5)

    def test_projection(self):
        """Ambos signos admiten un paso sobre T11B sin sobrepasar la escala."""
        for t in (0, 555, 10000):
            row = deepcopy(self.row)
            change(row, 8, 39, t)
            for sign in (-1, 1):
                high = min(10000, t+1)
                position(row, 8, 14, struct.pack('<h', sign*high))
                self.assertEqual(wire.admitted(row)[0].p11b, sign*high)
                position(row, 8, 14, struct.pack('<h', sign*(high+1)))
                with self.assertRaisesRegex(ValueError, 'proyeccion'):
                    wire.unpack(row)

    def test_geometry(self):
        """El recuento alternativo suma tonos por simbolo en extremos y cruces centrales."""
        for rb, nr in ((0, 1), (21, 2), (22, 6), (24, 3), (27, 2), (49, 1), (0, 50)):
            for cfi in (1, 2, 3):
                bits = [2*sum(8 if s in (1, 4, 7, 8, 11) else 12 for k in range(rb, rb+nr)
                              if s not in (5, 6) or not 22 <= k < 28) for s in range(cfi, 14)]
                q = dict(rb=rb, nr=nr, cfi=cfi, n0=sum(bits[:7-cfi]), n1=sum(bits[7-cfi:]))
                self.assertEqual(wire.geometry(q, 8), (sum(bits), 16*nr))
                for key in ('n0', 'n1'):
                    with self.assertRaisesRegex(ValueError, 'capacidades'):
                        wire.geometry(q | {key: q[key]+4}, 8)

    def test_transitions_and_tail(self):
        """Contrasta capacidad, sucesos disjuntos y los dos sentidos del cambio de cero."""
        def observe(counts, flag=0):
            raw = struct.pack('<7Hh3f', 18 | flag, *counts, *SAMPLE[5:])
            return wire.observation(self.row, 8, raw)

        for values in ((512, 1, 0, 0, 0), (0, 0, 512, 1, 0), (2, 0, 6, 0, 3),
                       (2, 0, 3, 0, 4), (511, 0, 2, 0, 2), (0, 0, 200, 200, 200)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                observe(values)
        for flag, counts in ((32, (0, 385, 0, 0, 0)), (64, (0, 0, 0, 385, 0)),
                             (128, (0, 0, 385, 0, 385))):
            with self.assertRaisesRegex(ValueError, 'cola'):
                observe(counts)
            with self.assertRaisesRegex(ValueError, 'cola'):
                observe((0,)*5, flag)
            observe(counts, flag)
            observe(tuple(min(x, 384) for x in counts))
        self.assertEqual(observe((512, 0, 0, 0, 0)).z_minus, 512)

    def test_calibration(self):
        """El octeto superior y el inferior cuentan en los ocho indices de calibracion."""
        row = synthetic(grants=range(104), calibration={i: 257+i for i in range(8)})
        host.validate(row, 0, A)
        for j in (*range(17), 47):
            changed = deepcopy(row)
            edit(changed, j, 64, b'\x02' if j != 2 else b'\x03')
            with self.subTest(j=j), self.assertRaises(ValueError):
                host.validate(changed, 0, A)
        for i, count in ((0, 513), (7, 65535)):
            with self.assertRaisesRegex(ValueError, 'calibracion'):
                wire.unpack(synthetic(calibration={i: count}))
        row = deepcopy(self.row)
        edit(row, 12, 64, b'\x01')
        with self.assertRaisesRegex(ValueError, 'calibracion'):
            wire.unpack(row)

    def test_applied(self):
        """La sombra no sustituye al primario ni permite equilibrar errores entre clases."""
        for left, right in (('az', 'xz'), ('ac', 'xc'), ('cb', 'cx'), ('ae', 'xe'), ('ap', 'xp')):
            row = deepcopy(self.row)
            row['gap'][left] += 1
            row['gap'][right] -= 1
            with self.subTest(key=left), self.assertRaisesRegex(ValueError, 'GAP'):
                wire.unpack(row)
        row = deepcopy(self.row)
        change(row, 8, 35, 3)
        change(row, 11, 35, 4)
        with self.assertRaisesRegex(ValueError, 'SMT'):
            host.validate(row, 0, A)
        # Cambiar un recorte viable en sombra no altera la decision ni el total GAP.
        for i, offset in ((8, 8), (10, 4)):
            row = deepcopy(self.row)
            position(row, i, offset, struct.pack('<H', 7))
            host.validate(row, 0, A)
            position(row, i, 12-offset, struct.pack('<H', 7))
            with self.assertRaisesRegex(ValueError, 'GAP'):
                host.validate(row, 0, A)

    def test_primary_vetoes(self):
        """Se conservan las sumas obligatorias, la aceptacion estricta y todos los vetos."""
        for i, value in ((3, 13), (11, 29), (101, 21)):
            row = deepcopy(self.row)
            change(row, i, 9, value)
            with self.assertRaisesRegex(ValueError, 'suma omitida'):
                host.validate(row, 0, A)
        with self.assertRaisesRegex(ValueError, 'CRC'):
            host.validate(synthetic(final={10}), 0, A)
        for group, field in (('si', 'sib1'), ('full', 'status1'), ('gap', 'ub'), ('gap', 'i1'),
                             ('mask', 'm1_1'), ('observer', 'format'), ('transport', 'damaged'),
                             ('pool', 'got'), ('bank', 'bad'), ('grid', 'mhz'), ('dual', 'busy'),
                             ('sched', 'errors'), ('batch', 'd6')):
            row = deepcopy(self.row)
            row[group][field] += 1
            with self.subTest(group=group, field=field), self.assertRaises(ValueError):
                host.validate(row, 0, A)
        for inv_name in (A, B):
            for index in range(2):
                row = synthetic(index, inv_name)
                row['probe'][0]['alt'] = 249999
                host.validate(row, index, inv_name)
                row['probe'][0]['alt'] += 1
                with self.assertRaisesRegex(ValueError, 'PROBE'):
                    host.validate(row, index, inv_name)
                row['probe'] = synthetic(index, A if inv_name == B else B)['probe']
                with self.assertRaisesRegex(ValueError, 'PROBE'):
                    host.validate(row, index, inv_name)


class SeriesTests(unittest.TestCase):
    """Valida procedencia, denominadores y criterios de admision con documentos en memoria."""

    @classmethod
    def setUpClass(cls):
        cls.files = documents()
        cls.good = cls.files.copy()
        # Exactamente veinte de ventaja y cinco reinicios positivos en cada desenlace.
        for block, deltas in ((A, (4, 4, 4, 0)), (B, (4, 4, 0, 0))):
            cls.good[block] = cls.files[block] | {
                'sessions': [cls.example(i, block, d) for i, d in enumerate(deltas)]}

    @staticmethod
    def example(index, block, delta, rescue_u=False, rescue_w=False, **kwargs):
        """Puede recuperar en la segunda lectura una primera fallida de uno de los brazos."""
        inv = int(PLAN[block][index])
        u = [8+2*j for j in range(48) if not is_w(j, inv)]
        w = [8+2*j for j in range(48) if is_w(j, inv)]
        hits = set(u[delta:] + w)
        if rescue_u:
            hits.add(u[0]+1)
        if rescue_w:
            hits.remove(w[0])
            hits.add(w[0]+1)
        return synthetic(index, block, grants=range(104), accepted=hits, **kwargs)

    def report(self, files, name):
        """Recoge el texto para comprobar tambien las ausencias y los motivos de veto."""
        with in_memory(files), redirect_stdout(StringIO()) as output:
            passed = metrics.report(name)
        self.output = output.getvalue()
        return passed

    def test_history(self):
        """Reconstruye copias complementarias y exige cada antecedente incluso con fallo."""
        files = deepcopy(self.files)
        packets = files['angle_b.json']['sessions'][-1]['transport']['packets']
        packets.pop(105)
        packets.pop(0)
        files['angle_b.json']['sessions'][-1]['status'] = 'veto PROBE'
        with in_memory(files):
            seen = metrics.history(CONTROL)
            self.assertEqual({k: len(v) for k, v in seen.items()}, {96: 68, 104: 18})
            for name in set(files)-set(PLAN):
                original = files.pop(name)
                with self.subTest(name=name), self.assertRaises(FileNotFoundError):
                    metrics.history(CONTROL)
                files[name] = original
            packets.pop(103)
            with self.assertRaisesRegex(ValueError, 'incompleto'):
                metrics.history(CONTROL)
        files = deepcopy(self.files)
        rows = files['angle_a.json']['sessions']
        rows[-1] = rows[0]
        with in_memory(files), self.assertRaisesRegex(ValueError, 'repetido'):
            metrics.history(CONTROL)
        rows.pop()
        with in_memory(files), self.assertRaisesRegex(ValueError, 'incompleto'):
            metrics.history(CONTROL)

    def test_history_replay(self):
        """Una sola ronda de una serie vetada sigue impidiendo la reutilizacion."""
        for name, size in (('spancheck.json', 96), ('confirm.json', 96), ('confirmhold.json', 104),
                           ('solocheck.json', 104), ('anglecheck.json', 104), ('angle_b.json', 104)):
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

    def test_repeated_prefix(self):
        """Los prefijos de A se contrastan con B aunque falte la primera copia de A."""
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
        """No se acepta otra imagen, un orden distinto ni campos extra o repetidos."""
        for changes in ({'order': '2332'}, {'sessions': {}}, {'sessions': [None]*5}, {'extra': 0}):
            files = self.files | {A: self.files[A] | changes}
            with in_memory(files), self.assertRaises(ValueError):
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
        with self.assertRaisesRegex(ValueError, 'gain_b'):
            metrics.evaluate(A)

    def test_reports(self):
        """El dictamen tecnico es independiente del contraste de los dos desenlaces."""
        self.assertTrue(self.report(self.files, CONTROL))
        for text in ('Y1 416/416', 'G1 192/192', 'SF5 208/208', 'SF6 208/208', 'PROBE 8/8',
                     '206/206', '14/14', '2/2', '190/190', 'Control tecnico GAIN PASS'):
            self.assertIn(text, self.output)
        self.assertTrue(self.report(self.files, A))
        self.assertIn('seleccion pendiente de B', self.output)
        self.assertFalse(self.report(self.files, B))
        self.assertIn('Integridad GAIN PASS 8/8', self.output)
        self.assertIn('Seleccion conjunta W FAIL', self.output)
        self.assertTrue(self.report(self.good, B))
        for text in ('G1 768/768', 'Y1 1664/1664', 'SF5 832/832', 'SF6 832/832', 'PROBE 32/32',
                     'pares 384/384', '56/56', '8/8', '760/760', '824/824', 'Seleccion conjunta W PASS',
                     'primera U 172/192 W 192/192', 'pareja U 172/192 W 192/192', 'positivos 5/8',
                     'modo agregado 2', 'modo agregado 3', 'gain_a.json modo 2', 'gain_b.json modo 3'):
            self.assertIn(text, self.output)

    def test_control(self):
        """Una cadencia lenta o cero asignaciones no impiden medir si el control es integro."""
        files = deepcopy(self.good)
        rows = files[CONTROL]['sessions']
        rows[0] = synthetic(0, CONTROL, grants=(), accepted=(), times={1: LIMIT+1, 103: LIMIT+2})
        self.assertTrue(self.report(files, CONTROL))
        self.assertIn('Cadencia 40 ms FAIL 204/206', self.output)
        self.assertIn('Calendario PASS 206/206', self.output)
        self.assertTrue(self.report(files, B))
        rows[0] = synthetic(0, CONTROL, steps={8: 6})
        self.assertFalse(self.report(files, CONTROL))
        self.assertIn('Calendario FAIL 205/206', self.output)
        for name in SERIES:
            with self.assertRaisesRegex(ValueError, 'control tecnico'):
                self.report(files, name)

    def test_cadence(self):
        """Un ciclo de exceso en cualquier zona invalida la seleccion sin ocultar el resto."""
        files = deepcopy(self.good)
        for i, observed in ((1, '55/56'), (7, '55/56'), (8, '7/8'), (9, '759/760'), (103, '759/760')):
            row = self.example(0, A, 4, times={i: LIMIT+1})
            files[A]['sessions'][0] = row
            self.assertFalse(self.report(files, B))
            for text in (observed, 'Cadencia 40 ms FAIL 823/824', 'Calendario PASS 824/824',
                         f'intervalo hasta PH {i} pasos 2 ciclos 9600001'):
                self.assertIn(text, self.output)
        files[A]['sessions'][0] = synthetic(0, A, steps={8: 6})
        self.assertFalse(self.report(files, B))
        self.assertIn('Calendario FAIL 823/824', self.output)
        files[A]['sessions'][0] = synthetic(0, A, times={8: 1})
        self.assertTrue(self.report(files, A))

    def test_missing(self):
        """Los intentos ausentes de A no bloquean B ni permiten seleccionar sobre seis."""
        files = deepcopy(self.good)
        files[A]['sessions'][1] = {}
        files[A]['sessions'].pop()
        self.assertFalse(self.report(files, A))
        self.assertFalse(self.report(files, B))
        self.assertIn('sesion 4 modo 3 inv 1 FAIL sin iniciar', self.output)
        self.assertIn('Integridad GAIN FAIL 6/8', self.output)
        self.assertIn('sin verificar 192', self.output)
        self.assertIn('gain_b.json sesion 4 modo 3 inv 0 integridad PASS', self.output)
        with in_memory(files):
            self.assertEqual(metrics.read_series(B)[1], {})
        files.pop(A)
        with self.assertRaises(FileNotFoundError):
            self.report(files, B)

    def test_endpoint_limits(self):
        """El techo, un rescate de U o perder la primera de W bastan para vetar el conjunto."""
        files = deepcopy(self.good)
        rows = files[A]['sessions']
        rows[0] = self.example(0, A, 3)
        self.assertFalse(self.report(files, B))
        self.assertIn('primera U 173/192 W 192/192 diferencia 19', self.output)
        self.assertIn('techo impide seleccionar True', self.output)
        for arm in ('u', 'w'):
            rows[0] = self.example(0, A, 4, **{'rescue_'+arm: True})
            self.assertFalse(self.report(files, B))
            a, b = (20, 19) if arm == 'u' else (19, 20)
            self.assertIn(f'primera diferencia {a} minimo 20', self.output)
            self.assertIn(f'pareja diferencia {b} minimo 20', self.output)

    def test_group_limits(self):
        """No se confunden los dos modos agregados con las cuatro celdas bloque y modo."""
        for deltas, passed in (((4, 4, 4, 0, 4, 4, 0, 0), True),
                               ((4, 4, 4, 0, 8, 0, 0, 0), False),
                               ((6, 1, 6, 1, 6, 1, 6, -3), False),
                               ((5, 5, 5, 5, 1, 1, -1, -1), False),
                               ((6, 6, 6, 6, 2, -1, 0, 0), True)):
            rows = [metrics.Trial(SERIES[i//4], i % 4+1, 2+i % 2, Counter(primera=12),
                                  Counter(primera=12+d)) for i, d in enumerate(deltas)]
            with self.subTest(deltas=deltas):
                self.assertEqual(metrics.summarize(rows, 'primera')[-1], passed)

    def test_entry(self):
        """Ejecuta FOLLOW e inversion contra memoria sin llegar a la apertura del puerto."""
        class Stream(base.SyntheticStream):
            def write(self, data):
                """Conserva solo el comando sintetico para comprobar el prefijo inv."""
                self.command = data
                return super().write(data)

        def state():
            return (fine_host.ORDER, fine_host.INVERSE, reusehold_host.INVERSE,
                    phase_host.schedule, phase_host.session, phase_host.report)

        original = state()
        streams = {name: [b'\r\n'.join(records(i, name))+b'\r\n' for i in range(len(inv))]
                   for name, inv in PLAN.items()}

        def simulate(port, image, name, order):
            self.assertEqual(order, host.OUTPUTS[name])
            self.assertEqual(state()[:3], (order, PLAN[name], PLAN[name]))
            self.assertEqual(phase_host.schedule(3), [1]*104)
            for i, mode in enumerate(order):
                row = dict(index=i+1, mode=int(mode), status='started', trace=[], ph=[])
                clock = SimpleNamespace(monotonic=count(time.monotonic(), 0.1).__next__, sleep=lambda n: None)
                with Stream(streams[name][i]) as stream, patch.object(phase_host, 'time', clock):
                    phase_host.session(stream, row, base.cd)
                    inv = int(PLAN[name][i])
                    self.assertTrue(stream.command.startswith((b'inv ' if inv else b'')+b'phase'+mode.encode()+b' '))
                    self.assertEqual(row, self.files[name]['sessions'][i])
                    self.assertEqual(state()[:3], (order, PLAN[name], PLAN[name]))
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
            for image, name in (('otra.bin', CONTROL), ('otra/gain.bin', CONTROL), (host.IMAGE, 'otro.json')):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, name])
            files.pop(B)
            files[CONTROL] = self.files[CONTROL] | {'sha256': '0'*64}
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['OFFLINE', host.IMAGE, B])
            self.assertEqual(run.call_count, 3)
            files[CONTROL] = self.files[CONTROL]
            run.side_effect = RuntimeError('simulacion de interrupcion')
            with self.assertRaisesRegex(RuntimeError, 'interrupcion'):
                host.main(['OFFLINE', host.IMAGE, B])
            self.assertEqual(state(), original)
        row = deepcopy(self.files[B]['sessions'][0])
        row['probe'][0]['alt'] = 250000
        with self.assertRaisesRegex(ValueError, 'PROBE'):
            host.validate(row, 0, B)
        self.assertEqual(state(), original)

    def test_empty_suite(self):
        """El descubrimiento vacio no permite acreditar una autoprueba satisfactoria."""
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                metrics.self_test()


if __name__ == '__main__':
    unittest.main()
