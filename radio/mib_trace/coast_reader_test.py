# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de COAST con lineas fragmentadas, documentos y puerto solo en memoria."""
import base64
from collections import Counter
from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
from fractions import Fraction
import hashlib
from io import StringIO
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import coast_host as host
import coast_metrics as metrics
import coast_scope as scope
import coast_wire as wire
import fine_host
import paced_reader_test as previous
import phase_host
import span_wire
from paced_reader_test import old

CONTROL, (A, B) = host.CONTROL, host.SERIES
PLAN = {CONTROL: '00', A: '0011', B: '1100'}
BASE = dict(zip(PLAN, previous.PLAN, strict=True))
ALL = range(104)
BINARY = b'imagen sintetica COAST'
DIGEST = hashlib.sha256(BINARY).hexdigest()
END = b'C1END count=48 err=0'


def records(index=0, name=A, *, grants=ALL, accepted=None, locks=None, secondary=None,
            allocations=None, masks=None, arena=True, **kwargs):
    """Genera C1 y las dos rondas Y1 con el calendario previo y sin usar el lector de COAST."""
    mode, inv = 2+index % 2, int(PLAN[name][index])
    kwargs.setdefault('salt', 2600 + 10*list(PLAN).index(name))
    lines = previous.records(index, BASE[name], grants=grants, accepted=accepted, **kwargs)
    end = lines.index(old.END)
    first = end-96
    clips, states, controls = [], [], []
    counts = Counter()
    y1 = []
    for i in ALL:
        fields = list(span_wire.BODY.unpack(base64.b64decode(lines[end+1+i][3:])[:-4]))
        grant, hit = bool(fields[2] & 16), bool(fields[2] & 32)
        cp = (locks or {}).get(i, 0)
        fields[2] = (fields[2] & ~8) | (8 if cp is not None else 0)
        fields[7] = cp or 0
        code = i % 8+1 if hit else 9 if grant else 0
        if i < 8:
            clip = (kwargs.get('calibration') or {}).get(i, 0) if grant else 0
            clips.extend(clip.to_bytes(2, 'little'))
        else:
            # W en ambas rutas. La posicion y el orden no cambian estos contadores.
            fields[35] = 5 if grant else 0
            clip = int(grant)
        states.append(code)
        if grant:
            side = 'a' if hit else 'x'
            counts[side+'z'] += fields[35]
            counts[side+'c'] += clip
            counts['cx' if not hit else 'cb' if code <= 4 else 'cr'] += bool(clip)
        y1.append(fields)

    packets = []
    for version in (3, 131):
        for values in y1:
            packets.append(old.body(span_wire.BODY.pack(version, *values[1:])))
    lines[end+1:end+209] = [b'Y1 '+p for p in packets]
    raw = [base64.b64decode(p) for p in packets]
    for pos, line in enumerate(lines):
        if not line.startswith((b'DUAL ', b'GAP ')):
            continue
        tag, *items = line.decode('ascii').split()
        fields = {k: int(v) for k, v in (s.split('=') for s in items)}
        if tag == 'DUAL':
            fields.update(jobs=208, joins=208, stack=1000)
        else:
            fields.update({k: counts[k] for k in ('az', 'xz', 'ac', 'xc', 'cb', 'cr', 'cx')})
        lines[pos] = old.base.line(tag, list(fields), **fields)

    previous_cp = None
    for i in range(8, 104):
        fields = y1[i]
        planned = old.control(i)
        apply = not (fields[2] & 8) and previous_cp is not None and not planned
        nominal = (8*fields[6]+62)//125
        other = nominal + (previous_cp if apply else fields[7])
        changed = other != nominal+fields[7]
        if fields[2] & 8:
            previous_cp = fields[7]
        a, b = states[i], (secondary or {}).get(i, states[i])
        if b:
            rb, nr, cfi, k = (allocations or {}).get(i, (1, 2, 2, 80))
            rv = (0, 2, 3, 1)[fields[4]//2]
            scores = (353, 454, 555, 51, 152, 556)
        else:
            rb = nr = cfi = k = 0
            rv = 255
            scores = (0,)*6
        ma, mb = (masks or {}).get(i, (2 if a else 0, (1 << (cfi-1)) if b else 0))
        compare = (not changed and a > 0) or (0 < a < 9 and 0 < b < 9)
        flags = int(old.is_w(i, inv)) + 2*planned + 132*(0 < b < 9) + 8*apply + 48*compare
        data = struct.pack('<10H8B', other, k, *scores, int(bool(a)), int(bool(b)),
                           rb, nr, cfi, rv, fields[4], ma, mb, flags)
        controls.append((data, a+16*b, int(arena and bool(a or b))))
    groups = []
    for version in (3, 131):
        for j in range(48):
            prefix = bytes((version, j, mode, inv)) + old.link(raw, j).to_bytes(4, 'little')
            (u, p, t), (v, q, s) = controls[2*j:2*j+2]
            cal = states[j//2] if j in range(0, 16, 2) else 0
            suffix = bytes([clips[j] if j < 16 else 0, p, q, cal + 16*t + 32*s])
            groups.append(b'C1 ' + old.body(prefix+u+v+suffix))
    return [*lines[:first], *groups, END, *lines[end+1:]]


def replay(lines, index=0, name=A):
    """Entrega al lector real fragmentos de bytes sinteticos sin abrir ningun dispositivo."""
    row = dict(mode=2+index % 2, inv=int(PLAN[name][index]), index=index+1,
               trace=[], ph=[], status='started')
    with host.configure(name), old.base.SyntheticStream(b'\r\n'.join(lines)+b'\r\n') as stream, \
            patch.object(phase_host, 'time', old.clock()):
        source = fine_host.InversePort(stream) if row['inv'] else stream
        phase_host.session(source, row, host.CoastRecords(old.base.cd, row))
    return row


def synthetic(index=0, name=A, **kwargs):
    """Construye un reinicio con los dos cierres antes de aplicar los vetos del informe."""
    return replay(records(index, name, **kwargs), index, name)


def edit(row, j, offset, data, turns=(0, 1)):
    """Altera C1 con CRC valido en las rondas especificadas."""
    old.edit({'twin': row['coast']}, j, offset, data, turns)


def change(row, i, field, value):
    """Altera ambas copias Y1 y recalcula los enlaces y los CRC exteriores de C1."""
    updated = row | {'twin': row['coast']}
    old.change(updated, i, field, value)
    updated.pop('twin')
    row.update(updated)


def flip(row, j, offset, mask=1):
    """Invierte el campo sin dejar una discrepancia trivial de CRC entre las copias."""
    raw = base64.b64decode(row['coast']['packets'][j])
    edit(row, j, offset, bytes([raw[offset] ^ mask]))


def documents():
    """Construye el historial sintetico con el veto de A2 y los diez nuevos intentos."""
    files = previous.documents()
    excluded = files[previous.SERIES[0]]['sessions'][1]
    excluded['status'] = 'veto PROBE'
    excluded['probe'][0]['alt'] = 250000
    files[host.IMAGE] = BINARY
    for name, inv in PLAN.items():
        rows = [synthetic(i, name) for i in range(len(inv))]
        files[name] = dict(order='23'*(len(inv)//2), sha256=DIGEST, sessions=rows)
    return files


def historical_hashes(files):
    """Sella las copias de prueba previamente a introducir cualquier alteracion."""
    return {name: hashlib.sha256(previous._encode(files[name])).hexdigest() for name in previous.PLAN}


@contextmanager
def in_memory(files, hashes=None):
    """Reemplaza solo el almacenamiento y las huellas de los archivos sinteticos."""
    with previous.in_memory(files), patch.object(scope, 'PACED_BIN', previous.DIGEST), \
            patch.object(scope, 'PACED_JSON', hashes or historical_hashes(files)):
        yield



class WireTests(unittest.TestCase):
    """Perturba cada mitad, sus enlaces y los acumulados sin usar ningun dato de campo."""

    @classmethod
    def setUpClass(cls):
        cls.row = synthetic()

    def test_order(self):
        """Comprueba todas las inversiones y el reparto por celda."""
        self.assertEqual(host.INVERSIONS, PLAN)
        for name, plan in PLAN.items():
            for i, inv in enumerate(map(int, plan)):
                row = synthetic(i, name)
                original = deepcopy(row)
                totals = host.validate(row, i, name)
                self.assertEqual(row, original)
                self.assertEqual(totals, Counter(Y1=208, C1=96, SF5=104, SF6=104, PROBE=4, pares=48,
                                                 completas=96, ausentes=0, identidades=16, comparaciones=80,
                                                 calidad=96, celdas=16))
                cells = Counter()
                for k, x in enumerate(wire.unpack(row), 8):
                    self.assertEqual((x.i, x.identity, x.b_first, x.applied, x.changed, x.arena),
                                     (k, old.control(k), old.is_w(k, inv), False, False, True))
                    self.assertEqual(x.a, x.b)
                    self.assertEqual((x.a.t01, x.a.t23, x.a.t11, x.a.d0, x.a.d1, x.a.d11),
                                     (353, 454, 555, 51, 152, 556))
                    self.assertEqual((x.a.n0, x.a.n1, x.a.k, x.a.clip, x.a.mask), (224, 288, 80, 1, 2))
                    cells[x.identity, x.b_first, x.a.phase, row['span'][k]['parity']] += 1
                self.assertEqual(len(cells), 16)
                self.assertTrue(all(n == (2 if k[0] else 10) for k, n in cells.items()))
                if name != CONTROL:
                    with self.assertRaisesRegex(ValueError, 'inversion'):
                        host.validate(row, i, B if name == A else A)
        for i in (-1, True, 1, 4):
            with self.assertRaises(ValueError):
                host.validate(self.row, i, A)

    def test_reference(self):
        """Ni la calibracion ni el acierto inicializan la conservacion y cero si la actualiza."""
        locks = {7: 11, 8: None, 9: None, 10: None, 11: -8, 12: None, 13: None,
                 14: 0, 15: None, 16: 13, 17: None, 18: None, 19: None, 20: None,
                 21: -2, 22: None, 23: None}
        row = synthetic(locks=locks, grants=set(ALL)-{11, 21}, accepted=())
        host.validate(row, 0, A)
        xs = {x.i: x for x in wire.unpack(row)}
        self.assertIsNone(xs[10].previous)
        self.assertFalse(xs[10].applied)
        self.assertEqual([x.i for x in xs.values() if x.applied], [12, 13, 15, 17, 18, 19, 22, 23])
        self.assertEqual([x.b.start-x.a.start for x in xs.values() if x.applied], [-8, -8, 0, 13, 13, 13, -2, -2])
        self.assertFalse(xs[15].changed)
        self.assertFalse(xs[20].applied)
        self.assertEqual(xs[22].previous, -2)
        self.assertTrue(all(x.outcome == '00' for x in xs.values()))
        for i in (10, 11, 12, 15, 20, 21, 22):
            for off, bit in ((0, 1), (27, 8)):
                trial = deepcopy(row)
                flip(trial, (i-8)//2, 8+28*(i % 2)+off, bit)
                with self.subTest(i=i, off=off), self.assertRaises(ValueError):
                    wire.unpack(trial)
        trial = deepcopy(row)
        change(trial, 10, 7, 1)
        with self.assertRaises(ValueError):
            host.validate(trial, 0, A)

    def test_asymmetry(self):
        """Los huecos permanecen en el plan. La calidad siempre exige dos asignaciones iguales."""
        row = synthetic(grants=set(ALL)-{12, 13}, locks={9: -7, **dict.fromkeys(range(10, 18))},
                        secondary={10: 0, 11: 0, 12: 2, 13: 0, 14: 9, 15: 3, 16: 1},
                        masks={10: (2, 2), 11: (2, 7), 13: (0, 1)},
                        allocations={14: (0, 6, 1, 320), 16: (22, 6, 1, 80)})
        host.validate(row, 0, A)
        xs = {x.i: x for x in wire.unpack(row)}
        self.assertEqual([xs[i].outcome for i in range(10, 17)], ['10', '10', '01', '00', '10', '01', '11'])
        self.assertEqual((xs[16].b.n0, xs[16].b.n1), (480, 864))
        self.assertEqual((xs[10].b.rv, xs[10].b.phase, xs[11].b.mask), (-1, 0, 7))
        self.assertFalse(xs[13].arena)
        counts = metrics.tally(metrics.positions(A, 0, row, None))
        self.assertEqual([counts[k] for k in ('previstas', 'verificadas', 'id_previstas', 'ambas',
                                               'solo_A', 'solo_B', 'ninguna', 'distinta', 'calidad')],
                         [80, 80, 16, 76, 2, 1, 1, 2, 74])
        self.assertEqual(counts['saldo'], counts['B']-counts['A'])
        for loc in range(2, 16, 2):
            trial = deepcopy(row)
            flip(trial, 1, 8+loc)
            with self.subTest(loc=loc), self.assertRaises(ValueError):
                wire.unpack(trial)
        for loc in (18, 20, 21, 22, 23, 24, 27):
            trial = deepcopy(row)
            flip(trial, 1, 8+loc, 4 if loc == 27 else 1)
            with self.subTest(loc=loc), self.assertRaises(ValueError):
                wire.unpack(trial)
        for j, offset in ((2, 8+16), (2, 67)):
            trial = deepcopy(row)
            flip(trial, j, offset, 32 if offset == 67 else 1)
            with self.assertRaises(ValueError):
                wire.unpack(trial)

    def test_identity(self):
        """Exige cada medida de las dos rutas aun en los agotamientos y fallos de ambas."""
        row = synthetic(accepted=())
        for j in (0, 1, 47):
            for loc in range(8, 64):
                trial = deepcopy(row)
                flip(trial, j, loc)
                with self.subTest(j=j, loc=loc), self.assertRaises(ValueError):
                    wire.unpack(trial)
        for j, loc, bit in ((0, 35, 16), (1, 35, 32), (1, 63, 128), (1, 65, 16),
                            (1, 66, 1), (1, 67, 64), (1, 67, 128), (1, 67, 1), (47, 64, 1)):
            trial = deepcopy(row)
            flip(trial, j, loc, bit)
            with self.subTest(j=j, loc=loc, bit=bit), self.assertRaises(ValueError):
                wire.unpack(trial)
        for all_arena in (False, True):
            row = synthetic(arena=all_arena)
            host.validate(row, 0, A)
            flip(row, 1, 67, 16)
            with self.assertRaisesRegex(ValueError, 'reserva'):
                host.validate(row, 0, A)

    def test_transport(self):
        """Prueba dano, omision, desorden, duplicado y tramas intercaladas en ambas rondas."""
        lines = records()
        end = lines.index(END)
        for pos in (end-96, end-48, end+1, end+105):
            for action in ('falta', 'duplicado', 'orden', 'dano'):
                broken = lines.copy()
                if action == 'falta':
                    broken.pop(pos)
                elif action == 'duplicado':
                    broken.insert(pos, lines[pos])
                elif action == 'orden':
                    broken[pos:pos+2] = reversed(broken[pos:pos+2])
                else:
                    broken[pos] = broken[pos][:-1]+b'!'
                with self.subTest(pos=pos, action=action), self.assertRaises(ValueError):
                    host.validate(replay(broken), 0, A)
        for pos, event in ((end-96, b' '+lines[end-96]), (end-36, lines[end-36]+b' '),
                           (end, END+b'\r'), (end, b'C1END count=048 err=0'),
                           (end+10, b'T1 otra'), (end+2, END), (end-6, lines[end+1]),
                           (end-96, b'GRID x'), (end+2, b'G1 x'), (end-1, b'PROBE x')):
            with self.subTest(pos=pos, event=event), self.assertRaises(ValueError):
                replay([*lines[:pos], event, *lines[pos:]])
        for pos in (end, end+209):
            with self.assertRaises(ValueError):
                host.validate(replay(lines[:pos]+lines[pos+1:]), 0, A)
        row = replay([*lines[:end+2], b'Y1 danada', *lines[end+4:]])
        self.assertEqual(row['transport']['missing'], [[1, 2], []])
        self.assertEqual(row['transport']['damaged'], 1)
        with self.assertRaisesRegex(ValueError, 'rondas Y1'):
            host.validate(row, 0, A)
        for closure in (b'C1END count=47 err=0', b'C1END count=48 err=1'):
            row = replay([*lines[:end], closure, *lines[end+1:]])
            self.assertEqual(len(row['transport']['packets']), 208)
            with self.assertRaisesRegex(ValueError, 'C1END'):
                host.validate(row, 0, A)

    def test_integrity(self):
        """Comprueba formatos, enlaces, CRC y copias distintas con CRC exterior correcto."""
        for pos in range(96):
            row = deepcopy(self.row)
            raw = bytearray(base64.b64decode(row['coast']['packets'][pos]))
            raw[-1] ^= 1
            row['coast']['packets'][pos] = base64.b64encode(raw).decode('ascii')
            with self.subTest(pos=pos), self.assertRaisesRegex(ValueError, 'CRC C1'):
                wire.packets(row)
        for j in (0, 1, 2, 3, 4, 5, 15, 16, 47):
            row = deepcopy(self.row)
            flip(row, j, 4)
            with self.assertRaisesRegex(ValueError, 'enlace'):
                wire.unpack(row)
        for off in (0, 1, 2, 3, 4, 36, 65):
            row = deepcopy(self.row)
            raw = base64.b64decode(row['coast']['packets'][48])
            edit(row, 0, off, bytes([raw[off]^1]), (1,))
            with self.assertRaises(ValueError):
                wire.unpack(row)
        for field in (dict(err=False), dict(count=48.0), dict(extra=0), dict(packets=None)):
            row = self.row | dict(coast=self.row['coast'] | field)
            with self.assertRaises(ValueError):
                wire.unpack(row)
        for name in ('twin', 'gain', 'truth', 'otra'):
            with self.assertRaises(ValueError):
                host.validate(self.row | {name: {}}, 0, A)
        row = deepcopy(self.row)
        row['ph'][8]['lock'] = 0
        with self.assertRaisesRegex(ValueError, 'reconstruccion Y1'):
            wire.unpack(row)

    def test_coverage(self):
        """Un doble hueco en la misma celda se veta aunque todas las otras tengan aciertos."""
        values = wire.unpack(self.row)
        for identity in (True, False):
            cell = {x.i for x in values if x.identity == identity and not x.b_first and x.a.phase == 0
                    and self.row['span'][x.i]['parity'] == 0}
            self.assertEqual(len(cell), 2 if identity else 10)
            host.validate(synthetic(grants=set(ALL)-(cell-{min(cell)})), 0, A)
            with self.assertRaisesRegex(ValueError, 'falta doble asignacion'):
                host.validate(synthetic(grants=set(ALL)-cell), 0, A)
            if not identity:
                locks = {i: None for i in cell}
                locks.update({i-1: 7 for i in cell})
                with self.assertRaisesRegex(ValueError, 'falta doble asignacion'):
                    host.validate(synthetic(locks=locks, secondary=dict.fromkeys(cell, 0)), 0, A)

    def test_geometry(self):
        """Los dos extremos del intervalo son inclusivos. Nunca se recorta un inicio."""
        self.assertEqual(host.advance(), 2850)
        for offset in (-1, 0, 2850, 2851):
            row = synthetic(offsets=dict.fromkeys(ALL, offset))
            if 0 <= offset <= 2850:
                host.validate(row, 0, A)
            else:
                with self.assertRaisesRegex(ValueError, 'offset'):
                    host.validate(row, 0, A)
        for i in (0, 7, 8, 10, 103):
            for start in (0, 364, 365):
                row = synthetic(locks={i: start-182}, offsets=dict.fromkeys(ALL, 2850))
                if start <= 364:
                    host.validate(row, 0, A)
                else:
                    with self.assertRaisesRegex(ValueError, f'PH{i}'):
                        host.validate(row, 0, A)
        for start in (364, 365):
            # PH9 justifica el delta. PH10 tiene otra posicion nominal y no detecta.
            row = synthetic(locks={9: start-182, 10: None}, offsets={9: 0, 10: 2850})
            host.check_geometry(row)
            if start <= 364:
                host.validate(row, 0, A)
            else:
                with self.assertRaisesRegex(ValueError, 'inicio fuera'):
                    host.validate(row, 0, A)

    def test_chronology(self):
        """Contrasta las cotas abiertas de 5356 intervalos y las transiciones del plan."""
        row = synthetic(period=Fraction(479998239, 100), offsets={i: 2750-i % 19 for i in ALL})
        host.validate(row, 0, A)
        points = [(0, 0)]
        for prev, curr in zip(row['ph'], row['ph'][1:]):
            steps, ticks = points[-1]
            points.append((steps+curr['step'], ticks+curr['dt']+curr['offset']-prev['offset']))
        spans = [(t-t0, s-s0) for j, (s, t) in enumerate(points) for s0, t0 in points[:j]]
        self.assertEqual(len(spans), 5356)
        self.assertEqual(host.grid_period(row['ph']), (max(Fraction(t-1, s) for t, s in spans),
                                                       min(Fraction(t+1, s) for t, s in spans)))
        for i in (0, 7, 8, 10, 103):
            damaged = deepcopy(row)
            change(damaged, i, 6, row['ph'][i]['offset']+2)
            wire.packets(damaged)
            host.check_geometry(damaged)
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, 'rejilla'):
                host.validate(damaged, 0, A)
        for kwargs in (dict(times={1: 9599999, 2: 9600001}), dict(steps={8: 2}, times={8: 9600000}),
                       dict(times={12: 31200000}), dict(times={103: 28800002})):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                host.validate(synthetic(**kwargs), 0, A)

    def test_changed(self):
        """Un inicio distinto permite resultados distintos pero conserva todas las puertas."""
        row = synthetic(locks={9: 3, 10: None, 11: None}, secondary={10: 1, 11: 9})
        host.validate(row, 0, A)
        for off, data in ((2, 520), (2, 64), (2, 1025), (18, 513),
                          *((k, 10001) for k in range(4, 16, 2))):
            trial = deepcopy(row)
            edit(trial, 1, 8+off, struct.pack('<H', data))
            with self.subTest(off=off, data=data), self.assertRaises(ValueError):
                wire.unpack(trial)
        for off, data in ((20, 49), (21, 0), (21, 1), (22, 3), (23, 3), (24, 2),
                          (25, 8), (26, 0), (26, 3), (26, 16), (26, 128)):
            trial = deepcopy(row)
            edit(trial, 1, 8+off, bytes([data]))
            with self.subTest(off=off, data=data), self.assertRaises(ValueError):
                wire.unpack(trial)
        for bit in (1, 2, 4, 8, 16, 32, 64, 128):
            for offset in (35, 63):
                trial = deepcopy(row)
                flip(trial, 1, offset, bit)
                with self.subTest(bit=bit, offset=offset), self.assertRaises(ValueError):
                    wire.unpack(trial)
        for side in (0, 4):
            for code in (0, 10, 11, 15):
                trial = deepcopy(row)
                edit(trial, 1, 65, bytes([(code << 4 | 3) if side else (16 | code)]))
                with self.assertRaises(ValueError):
                    wire.unpack(trial)

    def test_calibration(self):
        """El recorte de calibracion y la iteracion de cada ruta A cuadran con GAP."""
        row = synthetic(calibration={i: 300-i for i in range(8)})
        host.validate(row, 0, A)
        for j in range(16):
            for off in (64, 67):
                trial = deepcopy(row)
                flip(trial, j, off)
                with self.subTest(j=j, off=off), self.assertRaises(ValueError):
                    wire.unpack(trial)
        for k in ('g', 'x', 'ub', 'ur', 'cb', 'cr', 'cx', 'ae', 'ap', 'ac', 'az', 'xe',
                  'xp', 'xc', 'xz', *(f'i{j}' for j in range(1, 9))):
            trial = row | {'gap': row['gap'] | {k: row['gap'][k]+1}}
            with self.subTest(key=k), self.assertRaises(ValueError):
                wire.unpack(trial)

    def test_masks(self):
        """Una mascara SF5 sin asignacion se conserva y cualquier SF6 positivo veta."""
        row = synthetic(grants=set(ALL)-{10}, masks={10: (2, 2)})
        with self.assertRaisesRegex(ValueError, 'mascaras'):
            wire.unpack(row)
        row['mask'].update(m0_0=0, m0_2=104, a00=0, a20=1)
        row['hyp'].update(inferred0=0, inferred2=104)
        row['batch']['pos'] = 104
        host.validate(row, 0, A)
        for key, values in (('mask', dict(m1_0=103, m1_2=1)), ('mask', dict(a00=1, a20=0)),
                            ('batch', dict(fallback=1)), ('dual', dict(jobs=206, joins=206)),
                            ('si', dict(si_errors=1)), ('hyp', dict(uncertain=1))):
            trial = row | {key: row[key] | values}
            with self.subTest(key=key), self.assertRaises(ValueError):
                host.validate(trial, 0, A)
        row['probe'][0]['alt'] = 250000
        with self.assertRaisesRegex(ValueError, 'veto PROBE'):
            host.validate(row, 0, A)



class SeriesTests(unittest.TestCase):
    """Comprueba procedencia, exclusiones, decisiones y entrada del programa."""

    @classmethod
    def setUpClass(cls):
        cls.files = documents()
        cls.hashes = historical_hashes(cls.files)

    def audit(self, name, expected, files=None):
        """Toda salida restaura el calendario anterior incluso si hay vetos."""
        before = previous.state()
        with in_memory(files or self.files, self.hashes), redirect_stdout(StringIO()) as out:
            self.assertIs(metrics.report(name), expected)
        self.assertEqual(previous.state(), before)
        self.assertIsNone(scope._pins)
        return out.getvalue()

    def test_history(self):
        """Vincula las diez observaciones de PACED y conserva el veto original de A2."""
        with in_memory(self.files, self.hashes):
            seen = host.history(CONTROL)
            self.assertEqual({k: len(v) for k, v in seen.items()}, {96: 84, 104: 34})
        for name in (*previous.PLAN, previous.host.IMAGE):
            files = self.files | {name: previous._encode(self.files[name])+b' '}
            with self.subTest(name=name), in_memory(files, self.hashes), self.assertRaisesRegex(ValueError, 'SHA256'):
                host.history(CONTROL)
        data = deepcopy(self.files[previous.SERIES[0]])
        data['sessions'][1]['status'] = 'complete'
        with in_memory(self.files, self.hashes), self.assertRaisesRegex(ValueError, 'veto historico'):
            scope._reserve_paced({96: set(), 104: set()}, previous.SERIES[0], data)
        with in_memory(self.files, self.hashes):
            self.assertEqual(self.files[previous.SERIES[0]]['sessions'][1]['status'], 'veto PROBE')

    def test_control(self):
        """Los controles sin aciertos son validos. Un control con huecos bloquea los dos bloques."""
        data = deepcopy(self.files[CONTROL])
        data['sessions'] = [synthetic(i, CONTROL, accepted=()) for i in range(2)]
        files = self.files | {CONTROL: data}
        text = self.audit(CONTROL, True, files)
        for key in ('84 prefijos de 96 y 34 barridos de 104', 'Control tecnico COAST PASS',
                    'Integridad COAST PASS 2/2', 'Y1 416/416', 'C1 192/192', 'Total 11 0 10 0 01 0 00 160'):
            self.assertIn(key, text)
        self.assertNotIn('Magnitud absoluta', text)
        row = data['sessions'][1]
        del row['transport']['packets'][1:3]
        row['transport'].update(missing=[[1, 2], []], damaged=1)
        text = self.audit(CONTROL, False, files)
        for key in ('Integridad COAST FAIL 1/2', 'Control tecnico COAST FAIL', 'C1 96/192', 'Y1 208/416'):
            self.assertIn(key, text)
        with in_memory(files, self.hashes), patch.object(phase_host, 'run') as run:
            for name in host.SERIES:
                files.pop(name)
                with self.assertRaisesRegex(ValueError, 'control tecnico COAST'):
                    host.main(['OFFLINE', host.IMAGE, name])
            run.assert_not_called()

    def test_joint(self):
        """Las 128 identidades quedan aparte de 640 comparaciones aunque todos los inicios coincidan."""
        self.assertIn('B sigue previsto', self.audit(A, True))
        text = self.audit(B, True)
        for key in ('Integridad COAST PASS 8/8', 'Total calendario 640/640', 'identidades 128/128',
                    'Total admitido A geometria PH 832/832', 'Y1 1664/1664', 'C1 768/768', 'SF6 832/832',
                    'PROBE 32/32', 'pares 384/384', '824/824', '67/640', 'Direccion inconsistente',
                    'modo 2', 'modo 3', 'fase 0', 'fase 6', 'orden AB', 'orden BA', '9600000',
                    'iguales naturales 640', 'celdas 128/128', '96/286'):
            self.assertIn(key, text)

    def test_reuse(self):
        """Un prefijo repetido de 96 veto el reinicio aun cambiando las filas finales."""
        for first, second, i, j in ((CONTROL, A, 0, 0), (A, B, 2, 0), (B, B, 1, 3)):
            files = self.files | {name: deepcopy(self.files[name]) for name in {first, second}}
            original = files[first]['sessions'][i]
            copied = deepcopy(original)
            copied['index'] = j+1
            change(copied, 103, 7, 1)
            files[second]['sessions'][j] = copied
            if first == A:
                original['status'] = 'vetado'
                original['transport']['packets'] = original['transport']['packets'][104:200]
            with self.subTest(first=first), in_memory(files, self.hashes):
                self.assertEqual(metrics.read_series(second)[1], {j: 'barrido Y1 ya utilizado'})
        control = deepcopy(self.files[CONTROL])
        control['sessions'][1] = self.files[previous.SERIES[0]]['sessions'][1]
        with in_memory(self.files | {CONTROL: control}, self.hashes):
            self.assertEqual(metrics.read_series(CONTROL)[1], {1: 'barrido Y1 ya utilizado'})

    def test_veto(self):
        """Un intento vetado mantiene su lugar sin bloquear B ni autorizar un dictamen."""
        data = deepcopy(self.files[A])
        data['sessions'][0]['probe'][0]['alt'] = 250000
        data['sessions'][1] = {}
        data['sessions'][2]['coast']['err'] = 1
        data['sessions'].pop()
        files = self.files | {A: data}
        text = self.audit(B, False, files)
        for key in ('veto PROBE', 'sesion 4 modo 3 inv 1 FAIL sin iniciar', 'C1END',
                    'Integridad COAST FAIL 4/8', 'Total calendario 320/640',
                    'Direccion y magnitud sin evaluar', 'Total fuera de admision A geometria PH 208/416'):
            self.assertIn(key, text)
        self.assertNotIn('Magnitud absoluta', text)
        with in_memory(files, self.hashes), patch.object(phase_host, 'run', return_value=0) as run:
            self.assertEqual(metrics.read_series(B)[1], {})
            files.pop(B)
            self.assertEqual(host.main(['OFFLINE', host.IMAGE, B]), 0)
            run.assert_called_once_with('OFFLINE', host.IMAGE, B, '2323')
            files.pop(A)
            with self.assertRaises(FileNotFoundError):
                host.main(['OFFLINE', host.IMAGE, B])

    def test_documents(self):
        """Ningun archivo alterado o imagen anterior sustituye el documento original."""
        for name in PLAN:
            files = self.files | {name: self.files[name] | dict(sha256='0'*64)}
            with self.subTest(name=name), in_memory(files, self.hashes), self.assertRaisesRegex(ValueError, 'SHA256'):
                metrics.load(name)
        for binary in (b'', previous.OLD_IMAGE, previous.BINARY):
            with in_memory(self.files | {host.IMAGE: binary}, self.hashes), self.assertRaises(ValueError):
                host.pin_image(CONTROL)
        with host.scope(), patch.object(Path, 'read_bytes', side_effect=(b'primera', b'segunda')):
            host.check_image(CONTROL, hashlib.sha256(b'primera').hexdigest())
            with host.scope(), self.assertRaisesRegex(ValueError, 'cambio de archivo'):
                host.pin_image(A)
        for value in (dict(order='3223'), dict(sessions=[None]*5), dict(sessions={}), dict(extra=1)):
            with in_memory(self.files | {A: self.files[A] | value}, self.hashes), self.assertRaises(ValueError):
                metrics.load(A)
        with in_memory(self.files | {A: '{"order":"2323","order":"2323"}'}, self.hashes), \
                self.assertRaisesRegex(ValueError, 'duplicado'):
            metrics.load(A)
        with self.assertRaisesRegex(ValueError, 'coast_b'):
            metrics.evaluate(A)

    def test_entry(self):
        """Simula la entrada completa con lineas fragmentadas sin reservar un puerto."""
        before = previous.state()
        files = self.files.copy()
        fragments = {(name, i): b'\r\n'.join(records(i, name))+b'\r\n'
                     for name, inv in PLAN.items() for i in range(len(inv))}

        def measure(port, image, name, order):
            self.assertEqual((port, image, order), ('OFFLINE', host.IMAGE, host.OUTPUTS[name]))
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE), (order, PLAN[name]))
            self.assertIs(phase_host.report, host.report)
            self.assertEqual(phase_host.schedule(3), [1]*104)
            for i, mode in enumerate(order):
                row = dict(index=i+1, mode=int(mode), status='started', trace=[], ph=[])
                with old.base.SyntheticStream(fragments[name, i]) as stream, \
                        patch.object(phase_host, 'time', old.clock()):
                    phase_host.session(stream, row, old.base.cd)
                self.assertEqual(row, self.files[name]['sessions'][i])
            return 0

        with in_memory(files, self.hashes), patch.object(phase_host, 'run', side_effect=measure) as run:
            for name in PLAN:
                args = ['OFFLINE', host.IMAGE, name]
                with self.assertRaisesRegex(ValueError, 'sustituir'):
                    host.main(args)
                saved = files.pop(name)
                self.assertEqual(host.main(args), 0)
                files[name] = saved
                self.assertEqual(previous.state(), before)
            for image, name in ((previous.host.IMAGE, CONTROL), ('otra/coast.bin', CONTROL),
                                (host.IMAGE, previous.CONTROL)):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, name])
            self.assertEqual(run.call_count, 3)
            run.side_effect = RuntimeError('interrupcion simulada')
            files.pop(B)
            with self.assertRaisesRegex(RuntimeError, 'interrupcion'):
                host.main(['OFFLINE', host.IMAGE, B])
        self.assertEqual(previous.state(), before)

    def test_thresholds(self):
        """Prueba ambos signos y cada umbral con resultados producidos por el lector."""
        for deltas, sign, magnitude in (((14, 13, 13, 0, 13, 13, 0, 0), 1, False),
                                        ((15, 13, 13, 0, 13, 13, 0, 0), 1, True),
                                        ((17, 17, 0, 0, 17, 16, 0, 0), 0, True),
                                        ((16, 16, 16, 16, 3, 0, 0, 0), 0, True)):
            for factor in (-1, 1):
                rows = []
                for j, delta in enumerate(deltas):
                    name, index = (A, B)[j//4], j % 4
                    targets = [k for k in range(8, 104) if not old.control(k)][:delta]
                    locks = {8: 3, **dict.fromkeys(range(9, 104))}
                    row = synthetic(index, name, locks=locks, accepted=targets if factor < 0 else (),
                                    secondary=dict.fromkeys(targets, 9 if factor < 0 else 1))
                    host.validate(row, index, name)
                    rows.extend(metrics.positions(name, index, row, None))
                self.assertEqual(metrics.direction(rows)[:2], (factor*sign, magnitude))
        with self.assertRaisesRegex(ValueError, 'cobertura'):
            metrics.direction(rows[:-1])
        with self.assertRaisesRegex(ValueError, 'duplicada'):
            metrics.direction([*rows[:-1], rows[-2]])
        with self.assertRaisesRegex(ValueError, 'cobertura'):
            metrics.direction(metrics.positions(A, 0, None, 'sin iniciar') + rows[96:])

    def test_empty_suite(self):
        """El programa nunca acredita una bateria vacia."""
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                metrics.self_test()


if __name__ == '__main__':
    unittest.main()
