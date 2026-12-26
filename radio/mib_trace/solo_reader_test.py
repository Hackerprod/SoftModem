# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas en memoria de SOLO con dos rondas sinteticas completas por reinicio."""
import base64
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch
import zlib

import confirmhold_reader_test as old
import fine_host
import phase_host
import solo_host as host
import solo_metrics as metrics
from truth_metrics import LIMIT

BINARY = b'imagen sintetica SOLO'
DIGEST = hashlib.sha256(BINARY).hexdigest()
END = b'SO1END count=48 err=0'


def body(raw):
    """Calcula el CRC despues de cada mutacion semantica del paquete."""
    return base64.b64encode(raw + zlib.crc32(raw).to_bytes(4, 'little'))


def packets(row, outcomes=None):
    """Construye los bytes sin recurrir al desempaquetado ni al CRC encadenado del lector."""
    outcomes = outcomes or {}
    for version in (2, 130):
        for group in range(8):
            start = 8 + 12*group
            y1 = b''.join(base64.b64decode(p)[:101] for p in row['transport']['packets'][start:start+12])
            raw = bytearray(struct.pack('<BBBBI', version, group, row['mode'], 0, zlib.crc32(y1)))
            for j in range(group*6, group*6+6):
                second = row['join'][9 + 2*j]
                control = j % 8 in (0, 2) and second['trust'] and not second['used']
                state = cycles = 0
                if control or second['used']:
                    primary = second['accepted']
                    shadow = primary if control else outcomes.get(j, primary)
                    state = 0x31 if shadow else 9
                    if control or (shadow and primary):
                        state |= 0x40
                    cycles = 0x010203 + j
                raw.append(state)
                raw.extend(cycles.to_bytes(3, 'little'))
            yield b'SO1 ' + body(raw)


def records(index, *, salt=0, outcomes=None, **kwargs):
    """Ajusta el prefijo y las iteraciones de la serie original a los controles de SOLO."""
    offsets = {i: index + 1 + salt for i in range(104)}
    offsets.update(kwargs.pop('offsets', {}) or {})
    if kwargs.get('accepted') is None:
        grants = kwargs.get('grants')
        grants = {i for i in range(104) if i % 8 != 6} if grants is None else set(grants)
        kwargs['grants'] = grants
        kwargs['accepted'] = {i for i in grants if i % 8 in (0, 3, 7) or i % 16 == 12}
    lines = list(old.records(index, offsets=offsets, **kwargs))
    row = old.replay(index, lines)
    for tag, key in ((b'SI ', b'sib1'), (b'GAP ', b'ub')):
        pos = next(i for i, line in enumerate(lines) if line.startswith(tag))
        lines[pos] = lines[pos].replace(b' ' + key + b'=0 ', b' ' + key + b'=' +
                                        str(row['full']['status0']).encode('ascii') + b' ')
    first = next(i for i, line in enumerate(lines) if line.startswith(b'Y1 '))
    return [*lines[:first], *packets(row, outcomes), END, *lines[first:]]


def replay(index, lines):
    """Conserva los indices del calendario continuo sin conectar un dispositivo."""
    return old.replay(index, lines, host.SoloRecords)


def synthetic(index, *, salt=0, outcomes=None, **kwargs):
    """Genera el mismo esquema que el lector con desenlaces de sombra por pareja."""
    return replay(index, records(index, salt=salt, outcomes=outcomes, **kwargs))


def alter(row, j, state=None, cycles=None, turns=(0, 1)):
    """Modifica una sombra con CRC correcto y conserva las demas posiciones."""
    packets = row['solo']['packets']
    for turn in turns:
        pos = 8*turn + j//6
        raw = bytearray(base64.b64decode(packets[pos])[:-4])
        offset = 8 + 4*(j % 6)
        if state is not None:
            raw[offset] = state
        if cycles is not None:
            raw[offset+1:offset+4] = cycles.to_bytes(3, 'little')
        packets[pos] = body(raw).decode('ascii')


def change_y1(row, i, field, value):
    """Recalcula ambas rondas y los enlaces para aislar el veto semantico."""
    old.change(row, i, field, value)
    row['solo']['packets'] = [line[4:].decode('ascii') for line in packets(row)]


class SoloTests(unittest.TestCase):
    """No lee binarios ni registros de campo y no accede a dispositivos."""

    @classmethod
    def setUpClass(cls):
        cls.files = {name: dict(order=order, sha256=DIGEST,
                                sessions=[synthetic(i, salt=10*n) for i in range(len(order))])
                     for n, (name, order) in enumerate(host.OUTPUTS.items())}
        cls.rows = cls.files[host.CONTROL]['sessions']

    def test_baseline(self):
        """El unico grupo nuevo contiene el minimo de 16 cuerpos y dos contadores."""
        for i, row in enumerate(self.rows):
            prior = old.replay(i, [line for line in records(i) if not line.startswith(b'SO1')])
            self.assertEqual({k: v for k, v in row.items() if k != 'solo'}, prior)
            self.assertEqual(set(row['solo']), {'packets', 'count', 'err'})
            self.assertEqual(host.validate(row, i),
                             Counter(Y1=208, SO1=16, pares=48, PROBE=4, SF5=104, SF6=104,
                                     controles=12, paridad0=6, paridad1=6, sumas=18, sombras=30,
                                     **{'11': 12, '00': 6}))
            pairs = host.pairs(row)
            self.assertEqual(len(pairs), 48)
            self.assertEqual(pairs[:4], ((0x49, 0x010203), (0x71, 0x010204),
                                         (0x49, 0x010205), (0, 0)))
        for i in (True, -1, 1, 4):
            with self.assertRaises(ValueError):
                host.validate(self.rows[0], i)

    def test_envelope(self):
        """Rechaza grupos desplazados, sufijos y cierres fuera de orden."""
        lines = records(0)
        end = lines.index(END)
        first = end-16
        for pos, line in ((first, lines[first] + b' '), (first, b' '+lines[first]),
                          (first, lines[first][:-1]+b'='), (first, lines[first][:-1]+b'\xff'),
                          (end, END + b'\r'), (end, END + b' err=0'), (end, b'SO1END count=048 err=0')):
            modified = lines.copy()
            modified[pos] = line
            with self.subTest(pos=pos, line=line), self.assertRaises(ValueError):
                replay(0, modified)
        for pos in (first, first+8, end, end+1, end+105):
            reduced = lines.copy()
            reduced.pop(pos)
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                host.validate(replay(0, reduced), 0)
        for pos, extra in ((first, lines[first]), (first, lines[end+1]), (end, END),
                           (end+2, END), (end+209, lines[first])):
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                replay(0, [*lines[:pos], extra, *lines[pos:]])
        for replacement in (b'SO1END count=47 err=0', b'SO1END count=48 err=1'):
            modified = lines.copy()
            modified[end] = replacement
            row = replay(0, modified)
            self.assertEqual(len(row['transport']['packets']), 208)
            with self.assertRaisesRegex(ValueError, 'SO1END'):
                host.validate(row, 0)

    def test_transport(self):
        """La segunda ronda y los doce Y1 de enlace son obligatorios en cada grupo."""
        for changes in ({'err': False}, {'count': 48.0}, {'count': 0}, {'pairs': []}, {'packets': None}):
            row = deepcopy(self.rows[0])
            row['solo'].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                host.validate(row, 0)
        for pos in range(16):
            for byte in (0, 1, 2, 3, 4, 32):
                row = deepcopy(self.rows[0])
                pkt = row['solo']['packets']
                raw = bytearray(base64.b64decode(pkt[pos]))
                raw[byte] ^= 1
                pkt[pos] = (body(raw[:-4]) if byte < 32 else base64.b64encode(raw)).decode('ascii')
                with self.subTest(pos=pos, byte=byte), self.assertRaises(ValueError):
                    host.pairs(row)
        for first, second in ((0, 1), (7, 8), (14, 15)):
            row = deepcopy(self.rows[0])
            pkt = row['solo']['packets']
            pkt[first], pkt[second] = pkt[second], pkt[first]
            with self.assertRaises(ValueError):
                host.validate(row, 0)
        row = deepcopy(self.rows[0])
        alter(row, 47, cycles=1, turns=(1,))
        with self.assertRaisesRegex(ValueError, 'copias SO1'):
            host.validate(row, 0)
        for i in (8, 19, 20, 103):
            row = deepcopy(self.rows[0])
            old.change(row, i, 6, 31)
            with self.assertRaisesRegex(ValueError, 'enlace SO1'):
                host.validate(row, 0)
        for i in (0, 7):
            row = deepcopy(self.rows[0])
            old.change(row, i, 6, 31)
            host.validate(row, 0)

    def test_link_version(self):
        """La version previa tenia el mismo residuo para dos barridos distintos."""
        row = deepcopy(self.rows[0])
        old.change(row, 8, 6, 31)
        def link(sample, size):
            data = sample['transport']['packets'][8:20]
            return zlib.crc32(b''.join(base64.b64decode(p)[:size] for p in data))
        self.assertEqual(link(row, 105), link(self.rows[0], 105))
        self.assertNotEqual(link(row, 101), link(self.rows[0], 101))
        with self.assertRaisesRegex(ValueError, 'enlace SO1'):
            host.validate(row, 0)
        for pos in (0, 8):
            row = deepcopy(self.rows[0])
            packets = row['solo']['packets']
            raw = bytearray(base64.b64decode(packets[pos])[:-4])
            raw[0] = 1 if pos == 0 else 129
            packets[pos] = body(raw).decode('ascii')
            with self.assertRaisesRegex(ValueError, 'orden'):
                host.validate(row, 0)

    def test_flags_and_latency(self):
        """No confunde agotamiento con errores, ausencia ni fallo de identidad."""
        for j, state, cycles in ((0, 9, 1), (0, 0, 0), (0, 0x71, 1), (1, 0x31, 3),
                                 (1, 0x61, 3), (1, 0x51, 3), (1, 0x71, 0), (1, 0, 0),
                                 (1, 0x79, 5), (1, 0xF1, 1), (1, 10, 1), (1, 0x8a, 0),
                                 (1, 11, 1), (1, 15, 1), (1, 0x70, 1), (1, 0x49, 1),
                                 (3, 9, 1), (3, 0, 1), (3, 0x40, 0)):
            row = deepcopy(self.rows[0])
            alter(row, j, state, cycles)
            with self.subTest(j=j, state=state, cycles=cycles), self.assertRaises(ValueError):
                host.validate(row, 0)
        row = synthetic(0, grants=range(104), accepted=range(104))
        alter(row, 0, state=0x72)
        with self.assertRaisesRegex(ValueError, 'iteraciones'):
            host.validate(row, 0)
        row = deepcopy(self.rows[0])
        alter(row, 1, 0x78, 0xffffff)
        self.assertEqual(host.pairs(row)[1], (0x78, 0xffffff))
        host.validate(row, 0)

    def test_assignments(self):
        """Comprueba la obligacion de suma en ambos sentidos y la cobertura por paridad."""
        for i in (3, 11, 101):
            row = deepcopy(self.rows[0])
            # Retirar solo el bit used, conservando la aceptacion primaria.
            change_y1(row, i, 9, {3: 13, 11: 29, 101: 21}[i])
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, 'suma omitida'):
                host.validate(row, 0)
        row = deepcopy(self.rows[0])
        change_y1(row, 11, 13, 88)
        with self.assertRaises(ValueError):
            host.validate(row, 0)
        for index, key in ((10, 5), (11, 4), (11, 5), (11, 13)):
            row = deepcopy(self.rows[0])
            change_y1(row, index, key, -1)
            with self.subTest(index=index, key=key), self.assertRaises(ValueError):
                host.validate(row, 0)
        for row in (synthetic(0, accepted=(), grants=()), synthetic(0, accepted=(), grants=range(104)),
                    synthetic(0, accepted={i for i in range(104) if i % 8 == 0})):
            with self.assertRaisesRegex(ValueError, 'paridad'):
                host.validate(row, 0)
        row = synthetic(0, steps={11: 6}, used={i for i, j in enumerate(self.rows[0]['join'])
                                                if j['used'] and i != 11})
        host.validate(row, 0)
        self.assertFalse(metrics.scheduled(row))

    def test_primary(self):
        """Verifica vetos finales, de transporte, de trabajo y de contadores."""
        for group, field, delta in (('si', 'sib1', 1), ('full', 'status1', 1), ('gap', 'ub', -1),
                                    ('gap', 'ur', 1), ('gap', 'i1', 1), ('mask', 'm1_1', 1),
                                    ('observer', 'format', 1), ('transport', 'damaged', 1),
                                    ('pool', 'got', -1), ('bank', 'bad', 1), ('grid', 'mhz', -1),
                                    ('dual', 'busy', 1), ('sched', 'errors', 1), ('batch', 'd6', 1)):
            row = deepcopy(self.rows[0])
            row[group][field] += delta
            with self.subTest(group=group, field=field), self.assertRaises(ValueError):
                host.validate(row, 0)
        with self.assertRaisesRegex(ValueError, 'CRC'):
            host.validate(synthetic(0, final={10}), 0)

    def run_files(self, files, name, inspect=False):
        """Inyecta los tres documentos y una imagen en memoria sin crear archivos."""
        def text(path, encoding):
            self.assertEqual(encoding, 'utf8')
            value = files[path.name]
            return value if isinstance(value, str) else json.dumps(value)

        with patch.object(Path, 'read_bytes', return_value=BINARY), \
                patch.object(Path, 'read_text', text), redirect_stdout(StringIO()) as output:
            result = metrics.read_series(name) if inspect else metrics.report(name)
        self.output = output.getvalue()
        return result

    def test_reports(self):
        """Separa cada bloque de cuatro y sus metas del control tecnico."""
        for name in host.OUTPUTS:
            self.assertTrue(self.run_files(self.files, name))
            self.assertIn('Integridad SOLO PASS', self.output)
            if name == host.CONTROL:
                self.assertIn('206/206', self.output)
                self.assertNotIn('saldo', self.output)
            else:
                for fragment in ('Y1 832/832', 'SO1 64/64', 'SF5 416/416', 'SF6 416/416',
                                 'PROBE 16/16', 'pares 192/192', '380/380', '48/48', '356/356',
                                 '28/28', 'saldo 0/72', 'Recepcion y cadencia SOLO PASS'):
                    self.assertIn(fragment, self.output)
        files = deepcopy(self.files)
        # El control admite todos los CRC fallidos si hay dos paridades de identidad.
        grants = {i for i in range(104) if i % 2}
        files[host.CONTROL]['sessions'][0] = synthetic(0, grants=grants, accepted=(), times={9: LIMIT+1})
        self.assertTrue(self.run_files(files, host.CONTROL))
        for fragment in ('Control tecnico SOLO PASS', 'Objetivo 40 ms en B FAIL',
                         'Continuidad por reinicio FAIL'):
            self.assertIn(fragment, self.output)
        self.assertTrue(self.run_files(files, host.SERIES[0]))
        files[host.CONTROL]['sessions'][0] = synthetic(0, steps={8: 6})
        self.assertFalse(self.run_files(files, host.CONTROL))
        self.assertIn('205/206', self.output)
        for name in host.SERIES:
            with self.assertRaisesRegex(ValueError, 'control tecnico'):
                self.run_files(files, name)

    def test_continuity(self):
        """Un ciclo de exceso es fallo aunque la malla quede justo en el limite."""
        files = deepcopy(self.files)
        name = host.SERIES[0]
        rows = files[name]['sessions']
        rows[0] = synthetic(0, salt=10, times={8: LIMIT+1, 1: LIMIT+1})
        self.assertTrue(self.run_files(files, name))
        self.assertIn('380/380', self.output)
        rows[0] = synthetic(0, salt=10, times={103: LIMIT+1}, offsets={103: 10})
        self.assertFalse(self.run_files(files, name))
        self.assertIn('379/380', self.output)
        self.assertIn('Integridad SOLO PASS 4/4', self.output)
        self.assertTrue(self.run_files(files, host.SERIES[1]))
        for start, length, covered in ((4, 8, True), (4, 9, False), (0, 8, False), (88, 8, False)):
            hits = set(range(104)) - set(range(8+start, 8+start+length))
            rows[0] = synthetic(0, salt=10, grants=range(104), accepted=hits)
            with self.subTest(start=start, length=length):
                self.assertEqual(self.run_files(files, name), covered)
                self.assertIn('Integridad SOLO PASS', self.output)
                self.assertIn('racha maxima ' + str(length), self.output)

    def test_duplicates(self):
        """La primera fila queda reservada aun si falla y los indices no se compactan."""
        control, a, b = host.CONTROL, *host.SERIES
        for first, second in ((control, a), (control, b), (a, b), (a, a), (b, b)):
            files = deepcopy(self.files)
            previous = files[first]['sessions'][0]
            files[second]['sessions'][2] = previous | {'index': 3, 'seconds': 45}
            if first == a and second == b:
                files[a]['sessions'] = [previous | {'status': 'fallo'}]
                files[a]['sessions'][0]['transport'] = {'packets': previous['transport']['packets'][104:]}
            with self.subTest(first=first, second=second):
                data, invalid = self.run_files(files, second, inspect=True)
                self.assertEqual(invalid, {2: 'barrido Y1 ya utilizado'})
                self.assertEqual(len(data['sessions']), 4)
        files = deepcopy(self.files)
        files[a]['sessions'] = [files[a]['sessions'][0], {}, files[a]['sessions'][2]]
        self.assertFalse(self.run_files(files, a))
        self.assertIn('sin verificar 96', self.output)
        self.assertIn('sesion 2 modo 3 FAIL', self.output)
        self.assertIn('sesion 4 modo 3 FAIL sin iniciar', self.output)
        self.assertTrue(self.run_files(files, b))

    def test_metadata(self):
        """No permite otra imagen, otros turnos, sufijos ni claves JSON repetidas."""
        name = host.SERIES[0]
        for patch_data in ({'sha256': '0'*64}, {'order': '2332'}, {'sessions': self.rows*3},
                           {'sessions': {}}, {'extra': 1}):
            with self.subTest(changes=tuple(patch_data)), self.assertRaises(ValueError):
                self.run_files(self.files | {name: self.files[name] | patch_data}, name)
        with self.assertRaisesRegex(ValueError, 'duplicado'):
            self.run_files(self.files | {name: '{"order":"2323","order":"2323"}'}, name)
        with self.assertRaisesRegex(ValueError, 'desconocido'):
            self.run_files(self.files, 'otro.json')
        with self.assertRaisesRegex(ValueError, 'SHA256'):
            self.run_files(self.files | {host.CONTROL: self.files[host.CONTROL] | {'sha256': ''}}, name)

    def test_entry(self):
        """Simula FOLLOW y comprueba los calendarios antes de cada llamada sin acceder al puerto."""
        original = fine_host.ORDER, fine_host.INVERSE, phase_host.schedule

        def run(port, image, out, reader, validate, report):
            order = host.OUTPUTS[out]
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE), (order, '0'*len(order)))
            self.assertEqual(phase_host.schedule(3), [1]*104)
            self.assertIs(reader, host.SoloRecords)
            self.assertEqual(validate(self.rows[0], 0)['SO1'], 16)
            return 0

        with patch.object(host.follow_host, 'run', side_effect=run) as follow, \
                patch.object(Path, 'exists', return_value=False) as exists, \
                patch.object(Path, 'read_bytes', return_value=BINARY), \
                patch.object(metrics, 'read_json', return_value=self.files[host.CONTROL]) as read:
            for name in host.OUTPUTS:
                self.assertEqual(host.main(['OFFLINE', 'solo.bin', name]), 0)
                self.assertEqual((fine_host.ORDER, fine_host.INVERSE, phase_host.schedule), original)
            self.assertEqual(follow.call_count, 3)
            self.assertEqual(read.call_count, 2)
            self.assertTrue(all(c.args == (Path(host.CONTROL),) for c in read.call_args_list))
            read.return_value = self.files[host.CONTROL] | {'sessions': self.rows[:1]}
            for name in host.SERIES:
                with self.assertRaisesRegex(ValueError, 'control tecnico'):
                    host.main(['OFFLINE', 'solo.bin', name])
            for image, out in (('otra.bin', host.CONTROL), ('prueba/solo.bin', host.CONTROL),
                               ('solo.bin', 'otro.json')):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, out])
            exists.return_value = True
            with self.assertRaisesRegex(ValueError, 'sustituir'):
                host.main(['OFFLINE', 'solo.bin', host.CONTROL])
            self.assertEqual(follow.call_count, 3)

    def test_empty_suite(self):
        """Un descubrimiento vacio nunca cumple el ensayo del lector."""
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                metrics.self_test()


if __name__ == '__main__':
    unittest.main()
