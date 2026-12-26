# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de ANGLE con lineas, imagen y archivos simulados sin acceso a dispositivos."""
import base64
from collections import Counter
from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import struct
import unittest
from unittest.mock import patch
import zlib

import angle_host as host
import angle_metrics as metrics
import angle_wire as wire
import confirmhold_reader_test as old
import fine_host
import phase_host
from solo_reader_test import BINARY, DIGEST, body, records as previous
import span_wire
from truth_metrics import LIMIT

END = b'AG1END count=48 err=0'
VECTORS = ((300, 0), (0, -353), (-240, 320), (-454, 0), (-300, -400), (333, -444))


def link(y1, first):
    """Concatena los cuatro cuerpos en una sola operacion independiente del lector."""
    return zlib.crc32(b''.join(y1[i][:101] for i in (first, first+1, first+104, first+105)))


def records(index, **kwargs):
    """Conserva el guion de CONFIRMHOLD y genera los dos envios sin usar el lector AG1."""
    lines = [v for v in previous(index, **kwargs) if not v.startswith(b'SO1')]
    y1 = [base64.b64decode(v[3:]) for v in lines if v.startswith(b'Y1 ')]
    start = next(i for i, v in enumerate(lines) if v.startswith(b'Y1 '))
    packets = []
    for version in (1, 129):
        for j in range(48):
            first = 8 + 2*j
            grants = [int(bool(y1[i][3] & 16)) for i in (first, first+1)]
            header = bytes((version, j, 2+index % 2, grants[0]+4*grants[1]))
            raw = header + link(y1, first).to_bytes(4, 'little')
            raw += b''.join(struct.pack('<hh', x*g, y*g) for g in grants for x, y in VECTORS)
            packets.append(b'AG1 ' + body(raw))
    return [*lines[:start], *packets, END, *lines[start:]]


def replay(index, lines):
    """El flujo de bytes en memoria sustituye al puerto en el lector de produccion."""
    return old.replay(index, lines, host.AngleRecords)


def synthetic(index, **kwargs):
    """Construye un solo reinicio con su indice original."""
    return replay(index, records(index, **kwargs))


def edit(row, pair, offset, value, turns=(0, 1)):
    """Recalcula el CRC exterior para que la prueba ejercite el contenido modificado."""
    packets = row['angle']['packets']
    for turn in turns:
        pos = pair + 48*turn
        raw = bytearray(base64.b64decode(packets[pos])[:-4])
        raw[offset:offset+len(value)] = value
        packets[pos] = body(raw).decode('ascii')


def vector(row, i, k, x, y, turns=(0, 1)):
    """Cambia una proyeccion en una o las dos rondas sin tocar la otra posicion."""
    j, pos = divmod(i-8, 2)
    edit(row, j, 8 + 24*pos + 4*k, struct.pack('<hh', x, y), turns)


def change(row, i, field, value):
    """Corrige el enlace de la pareja al modificar las dos copias Y1."""
    old.change(row, i, field, value)
    if i >= 8:
        j = (i-8)//2
        y1 = [base64.b64decode(p) for p in row['transport']['packets']]
        edit(row, j, 4, link(y1, 8+2*j).to_bytes(4, 'little'))


def documents():
    """Simula los tres bloques y da un prefijo distinto a cada antecedente historico."""
    files = {name: dict(order=order, sha256=DIGEST,
                        sessions=[synthetic(i, salt=10*n) for i in range(len(order))])
             for n, (name, order) in enumerate(host.OUTPUTS.items())}
    number = 0
    for (size, order), names in metrics.ARCHIVE.items():
        for name in names:
            rows = []
            for i in range(len(order)):
                number += 1
                source = files[host.CONTROL]['sessions'][i % 2]['transport']['packets']
                packets = []
                for start in (0, 104):
                    # Cambiar el anticipo de PH0 basta para identificar un barrido sintetico.
                    fields = list(span_wire.decode(source[start].encode('ascii')))
                    fields[6] = 100+number
                    packets.append(body(span_wire.BODY.pack(*fields)).decode('ascii'))
                    packets.extend(source[start+1:start+size])
                rows.append(dict(status='fallo', transport=dict(packets=packets)))
            files[name] = dict(order=order, sha256=DIGEST, sessions=rows)
    return files


@contextmanager
def in_memory(files):
    """Todas las rutas se resuelven en el diccionario incluso si se espera un error."""
    def read(path, encoding):
        if path.name not in files:
            raise FileNotFoundError(path.name)
        value = files[path.name]
        return value if isinstance(value, str) else json.dumps(value)

    with patch.object(Path, 'read_text', read), patch.object(Path, 'read_bytes', return_value=BINARY), \
            patch.object(Path, 'exists', lambda path: path.name in files):
        yield


class WireTests(unittest.TestCase):
    """Separa los defectos de trama, enlace, representacion y semantica de la decision."""

    @classmethod
    def setUpClass(cls):
        cls.rows = [synthetic(i) for i in range(2)]

    def test_baseline(self):
        """Los grupos originales son identicos y la posicion se conserva aun sin medida."""
        for i, row in enumerate(self.rows):
            prior = old.replay(i, [v for v in records(i) if not v.startswith(b'AG1')])
            self.assertEqual(prior, {k: v for k, v in row.items() if k != 'angle'})
            self.assertEqual(host.validate(row, i), Counter(Y1=208, AG1=96, SF5=104, SF6=104,
                                                            PROBE=4, pares=48, completas=84, ausentes=12))
            self.assertEqual(set(row['angle']), {'count', 'err', 'packets'})
            values = wire.admitted(row)
            self.assertEqual(len(values), 96)
            for ph, v in enumerate(values, 8):
                self.assertEqual(v, VECTORS if ph % 8 != 6 else None)
        for i in (True, -1, 1, 4):
            with self.assertRaises(ValueError):
                host.validate(self.rows[0], i)

    def test_envelope(self):
        """Ninguna copia, etiqueta o cierre puede desplazarse ni ocultar trazas extra."""
        lines = records(0)
        end = lines.index(END)
        first = end-96
        for pos, replacement in ((first, b' '+lines[first]), (first, lines[first]+b' '),
                                 (first, lines[first][:-1]+b'='), (first, lines[first][:-1]+b'\xff'),
                                 (end, END+b'\r'), (end, END+b' err=0'), (end, b'AG1END count=048 err=0')):
            modified = lines.copy()
            modified[pos] = replacement
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                replay(0, modified)
        for pos in (first, first+48, end, end+1, end+105, end+209):
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                host.validate(replay(0, lines[:pos]+lines[pos+1:]), 0)
        for pos, extra in ((first, lines[first]), (first, lines[end+1]), (end, END),
                           (end+2, END), (end+209, lines[first]), (first, b'SO1 x'),
                           (end+1, b'TR1 x'), (end+2, b'BND x'), (first, b'X1 x'),
                           (first, b'AG2 x'), (end+1, b'GRID x'), (end+210, b'AG1 x')):
            with self.subTest(pos=pos), self.assertRaises(ValueError):
                replay(0, [*lines[:pos], extra, *lines[pos:]])

    def test_closure(self):
        """Un error declarado conserva Y1 para diagnostico pero nunca permite la admision."""
        for closure in (b'AG1END count=47 err=0', b'AG1END count=48 err=1'):
            lines = records(0)
            lines[lines.index(END)] = closure
            row = replay(0, lines)
            self.assertEqual(len(row['transport']['packets']), 208)
            with self.assertRaisesRegex(ValueError, 'AG1END'):
                host.validate(row, 0)
        for changes in ({'err': False}, {'count': 48.0}, {'count': 0}, {'extra': []}, {'packets': None}):
            row = deepcopy(self.rows[0])
            row['angle'].update(changes)
            with self.subTest(fields=tuple(changes)), self.assertRaises(ValueError):
                host.validate(row, 0)
        for key in ('solo', 'truth', 'closure', 'boundary', 'otra'):
            with self.assertRaises(ValueError):
                host.validate(self.rows[0] | {key: {}}, 0)

    def test_rounds(self):
        """Fuerza el control externo en todos los paquetes y el orden en los dos extremos."""
        row = deepcopy(self.rows[0])
        packets = row['angle']['packets']
        for pos in range(96):
            original = packets[pos]
            raw = bytearray(base64.b64decode(original))
            raw[-1] ^= 1
            packets[pos] = base64.b64encode(raw).decode('ascii')
            with self.subTest(pos=pos), self.assertRaisesRegex(ValueError, 'CRC AG1'):
                wire.unpack(row)
            packets[pos] = original
        for pos in (0, 47, 48, 95):
            original = packets[pos]
            for byte in (0, 1, 2, 4):
                raw = bytearray(base64.b64decode(original)[:-4])
                raw[byte] ^= 1
                packets[pos] = body(raw).decode('ascii')
                with self.subTest(pos=pos, byte=byte), self.assertRaises(ValueError):
                    wire.admitted(row)
            for invalid in ('', original+'=', original[1:]+' ', original[:-1]+'=', '!'*80, None):
                packets[pos] = invalid
                with self.assertRaises(ValueError):
                    host.validate(row, 0)
            packets[pos] = original
        for left, right in ((0, 1), (47, 48), (94, 95)):
            packets[left], packets[right] = packets[right], packets[left]
            with self.assertRaises(ValueError):
                host.validate(row, 0)
            packets[left], packets[right] = packets[right], packets[left]
        vector(row, 103, 5, 333, 444, (1,))
        with self.assertRaisesRegex(ValueError, 'copias AG1'):
            host.validate(row, 0)

    def test_link(self):
        """Cuatro cuerpos sin CRC, en orden, atan cada pareja a la posicion correcta."""
        for i in (0, 7, 8, 9, 10, 102, 103):
            row = deepcopy(self.rows[0])
            old.change(row, i, 6, 31)
            if i < 8:
                host.validate(row, 0)
            else:
                with self.assertRaisesRegex(ValueError, 'enlace AG1'):
                    host.validate(row, 0)
        y1 = [base64.b64decode(p) for p in self.rows[0]['transport']['packets']]
        for indices, length in (((8, 9, 112, 113), 105), ((8, 9), 101), ((8, 112, 9, 113), 101)):
            row = deepcopy(self.rows[0])
            crc = zlib.crc32(b''.join(y1[i][:length] for i in indices))
            edit(row, 0, 4, crc.to_bytes(4, 'little'))
            with self.assertRaisesRegex(ValueError, 'enlace AG1'):
                host.validate(row, 0)
        for pos in (0, 8, 103, 104, 112, 207):
            row = deepcopy(self.rows[0])
            row['transport']['packets'].pop(pos)
            with self.assertRaises(ValueError):
                wire.admitted(row)

    def test_states(self):
        """Los estados son independientes del CRC y los bits de reserva siempre son cero."""
        for mask in (*range(16), 0x15, 0x25, 0x45, 0x85, 0xff):
            if mask == 5:
                continue
            row = deepcopy(self.rows[0])
            edit(row, 0, 3, bytes([mask]))
            with self.subTest(mask=mask), self.assertRaises(ValueError):
                host.validate(row, 0)
        for grants in ((), (8,), (9,), (8, 9), range(104)):
            row = synthetic(0, grants=grants, accepted=())
            host.validate(row, 0)
            values = wire.admitted(row)
            self.assertEqual(tuple(x is not None for x in values), tuple(i in grants for i in range(8, 104)))
        row = synthetic(0, grants=(), accepted=())
        vector(row, 103, 5, 0, -1)
        with self.assertRaisesRegex(ValueError, 'sin asignacion'):
            host.validate(row, 0)

    def test_signed_vectors(self):
        """Todas las magnitudes se auditan por separado y el cero valido sigue siendo una medida."""
        for k, (x, y) in enumerate(VECTORS):
            for i in (8, 103):
                row = deepcopy(self.rows[0])
                vector(row, i, k, 0, 0)
                with self.subTest(k=k, i=i), self.assertRaisesRegex(ValueError, 'norma AG1'):
                    host.validate(row, 0)
            row = deepcopy(self.rows[0])
            vector(row, 9, k, -x, -y)
            if k == 0:
                with self.assertRaisesRegex(ValueError, 'direccion'):
                    host.validate(row, 0)
            else:
                # La norma no permite verificar por si sola el signo de las otras cinco.
                self.assertEqual(wire.admitted(row)[1][k], (-x, -y))
        row = deepcopy(self.rows[0])
        change(row, 8, 39, 0)
        vector(row, 8, 5, 0, 0)
        host.validate(row, 0)
        self.assertEqual(wire.admitted(row)[0][5], (0, 0))

    def test_limits(self):
        """Los limites se aplican antes de reducir decimales o interpretar la direccion."""
        row = deepcopy(self.rows[0])
        change(row, 8, 39, 10000)
        for sign in (-1, 1):
            vector(row, 8, 5, sign*10000, 158)
            host.validate(row, 0)
            for x, y, reason in ((10000, 159, 'norma'), (10001, 0, 'rango'), (0, 10001, 'rango')):
                vector(row, 8, 5, sign*x, sign*y)
                with self.assertRaisesRegex(ValueError, reason):
                    host.validate(row, 0)
        row = deepcopy(self.rows[0])
        change(row, 8, 20, 10000)
        for sign in (-1, 1):
            vector(row, 8, 0, 10000, sign*6)
            host.validate(row, 0)
            vector(row, 8, 0, 10000, sign*7)
            with self.assertRaisesRegex(ValueError, 'direccion'):
                host.validate(row, 0)
            change(row, 8, 21, sign*1571)
            vector(row, 8, 0, 0, sign*10000)
            self.assertEqual(wire.admitted(row)[0][0], (0, sign*10000))
            vector(row, 8, 0, 0, -sign*10000)
            with self.assertRaisesRegex(ValueError, 'direccion'):
                wire.admitted(row)
            change(row, 8, 21, 0)

    def test_primary(self):
        """No se heredan las sombras de SOLO pero si la suma obligatoria y los vetos de SI."""
        for i, value in ((3, 13), (11, 29), (101, 21)):
            row = deepcopy(self.rows[0])
            change(row, i, 9, value)
            with self.assertRaisesRegex(ValueError, 'suma omitida'):
                host.validate(row, 0)
        for group, field in (('si', 'sib1'), ('full', 'status1'), ('gap', 'ub'), ('gap', 'i1'),
                             ('mask', 'm1_1'), ('observer', 'format'), ('transport', 'damaged'),
                             ('pool', 'got'), ('bank', 'bad'), ('grid', 'mhz'), ('dual', 'busy'),
                             ('sched', 'errors'), ('batch', 'd6')):
            row = deepcopy(self.rows[0])
            row[group][field] += 1
            with self.subTest(group=group, field=field), self.assertRaises(ValueError):
                host.validate(row, 0)
        with self.assertRaisesRegex(ValueError, 'CRC'):
            host.validate(synthetic(0, final={10}), 0)


class SeriesTests(unittest.TestCase):
    """Comprueba las reservas entre bloques y el dictamen de cada meta por separado."""

    @classmethod
    def setUpClass(cls):
        cls.files = documents()

    def report(self, files, name):
        """Captura solo el texto del informe para verificar sus denominadores."""
        with in_memory(files), redirect_stdout(StringIO()) as output:
            result = metrics.report(name)
        self.output = output.getvalue()
        return result

    def test_history(self):
        """Admite reconstrucciones complementarias y exige los trece archivos completos."""
        files = deepcopy(self.files)
        packets = files['balance.json']['sessions'][-1]['transport']['packets']
        packets.pop(97)
        packets.pop(0)
        files['tone.json']['sessions'][5]['transport']['packets'].pop(0)
        with in_memory(files):
            seen = metrics.history(host.CONTROL)
            self.assertEqual({size: len(v) for size, v in seen.items()}, {96: 58, 104: 8})
            for name in set(files) - set(host.OUTPUTS):
                data = files.pop(name)
                with self.subTest(name=name), self.assertRaises(FileNotFoundError):
                    metrics.history(host.CONTROL)
                files[name] = data
            packets.pop(95)
            with self.assertRaisesRegex(ValueError, 'incompleto'):
                metrics.history(host.CONTROL)
        files = deepcopy(self.files)
        previous = files['soloarenacheck.json']['sessions']
        previous[1] = previous[0]
        with in_memory(files), self.assertRaisesRegex(ValueError, 'repetido'):
            metrics.history(host.CONTROL)
        previous.pop()
        with in_memory(files), self.assertRaisesRegex(ValueError, 'incompleto'):
            metrics.history(host.CONTROL)

    def test_history_replay(self):
        """La ronda restante de un historico fallido impide tambien un barrido prolongado."""
        for name, size in (('spancheck.json', 96), ('confirm.json', 96), ('confirmhold.json', 104),
                           ('solocheck.json', 104), ('soloarenacheck.json', 104)):
            files = deepcopy(self.files)
            old_row = files[name]['sessions'][0]
            row = files[host.CONTROL]['sessions'][0]
            old_row['transport']['packets'] = row['transport']['packets'][104:104+size]
            change(row, 103, 6, 92)
            with self.subTest(name=name), in_memory(files):
                self.assertIn('ya utilizado', metrics.read_series(host.CONTROL)[1][0])
                with self.assertRaisesRegex(ValueError, 'control tecnico'):
                    metrics.check_control(host.SERIES[0])

    def test_repeated_prefix(self):
        """Una cola nueva no legitima las primeras 96 posiciones de otro reinicio."""
        control, a, b = host.CONTROL, *host.SERIES
        for first, second in ((control, a), (control, b), (a, b), (a, a), (b, b)):
            files = deepcopy(self.files)
            original = files[first]['sessions'][0]
            current = deepcopy(original)
            current['index'] = 3
            change(current, 103, 6, 63)
            host.validate(current, 2)
            files[second]['sessions'][2] = current
            if first == a and second == b:
                # Solo quedan 96 filas de la segunda copia de A. B se mide de todas formas.
                original['status'] = 'fallo'
                original['transport']['packets'] = original['transport']['packets'][104:200]
            with self.subTest(first=first, second=second), in_memory(files):
                self.assertEqual(metrics.read_series(second)[1], {2: 'barrido Y1 ya utilizado'})

    def test_metadata(self):
        """Veta esquemas ajenos, claves repetidas e imagen distinta en cualquier fase."""
        a, b = host.SERIES
        for changes in ({'order': '2332'}, {'sessions': {}}, {'sessions': [None]*5}, {'extra': 0}):
            files = self.files | {a: self.files[a] | changes}
            with self.subTest(fields=tuple(changes)), in_memory(files), self.assertRaises(ValueError):
                metrics.read_series(a)
        with in_memory(self.files | {a: '{"order":"2323","order":"2323"}'}), \
                self.assertRaisesRegex(ValueError, 'duplicado'):
            metrics.read_series(a)
        for name in host.OUTPUTS:
            files = self.files | {name: self.files[name] | {'sha256': '0'*64}}
            with self.subTest(name=name), in_memory(files), self.assertRaisesRegex(ValueError, 'SHA256'):
                metrics.read_series(b)
        with in_memory(self.files), self.assertRaisesRegex(ValueError, 'desconocido'):
            metrics.read_series('otro.json')

    def test_reports(self):
        """El control separa todos los pasos del objetivo de duracion y de los aciertos."""
        for name in host.OUTPUTS:
            self.assertTrue(self.report(self.files, name))
            self.assertIn('Integridad ANGLE PASS', self.output)
            if name == host.CONTROL:
                self.assertIn('206/206', self.output)
                self.assertIn('AG1 192/192', self.output)
            else:
                for fragment in ('AG1 384/384', 'Y1 832/832', 'SF5 416/416', 'SF6 416/416',
                                 'PROBE 16/16', 'pares 192/192', '380/380', '48/48', '356/356',
                                 '28/28', '412/412', 'Recepcion y cadencia ANGLE PASS'):
                    self.assertIn(fragment, self.output)
        files = deepcopy(self.files)
        control = files[host.CONTROL]['sessions']
        control[0] = synthetic(0, grants=(), accepted=(), times={9: LIMIT+1})
        self.assertTrue(self.report(files, host.CONTROL))
        self.assertIn('Objetivo 40 ms en B FAIL', self.output)
        self.assertIn('Continuidad por reinicio FAIL', self.output)
        self.assertTrue(self.report(files, host.SERIES[0]))
        control[0] = synthetic(0, steps={8: 6})
        self.assertFalse(self.report(files, host.CONTROL))
        self.assertIn('205/206', self.output)
        for name in host.SERIES:
            with self.assertRaisesRegex(ValueError, 'control tecnico'):
                self.report(files, name)

    def test_cadence(self):
        """Un ciclo de exceso interno falla aunque la calibracion no intervenga en la meta."""
        files = deepcopy(self.files)
        a, b = host.SERIES
        rows = files[a]['sessions']
        rows[0] = synthetic(0, salt=10, times={8: LIMIT+1, 1: LIMIT+1})
        self.assertTrue(self.report(files, a))
        self.assertIn('380/380', self.output)
        rows[0] = synthetic(0, salt=10, times={103: LIMIT+1}, offsets={103: 10})
        self.assertFalse(self.report(files, a))
        self.assertIn('379/380', self.output)
        self.assertIn('Integridad ANGLE PASS 4/4', self.output)
        self.assertTrue(self.report(files, b))
        for start, length, expected in ((4, 8, True), (4, 9, False), (0, 8, False), (88, 8, False)):
            hits = set(range(104)) - set(range(8+start, 8+start+length))
            rows[0] = synthetic(0, salt=10, grants=range(104), accepted=hits)
            with self.subTest(start=start, length=length):
                self.assertEqual(self.report(files, a), expected)
                self.assertIn('racha maxima ' + str(length), self.output)
                self.assertIn('Objetivo 40 ms en B PASS', self.output)

    def test_missing(self):
        """No se eliminan ausencias ni se condiciona el segundo bloque al exito del primero."""
        files = deepcopy(self.files)
        a, b = host.SERIES
        files[a]['sessions'][1] = {}
        files[a]['sessions'].pop()
        self.assertFalse(self.report(files, a))
        self.assertIn('sin verificar 96', self.output)
        self.assertIn('sesion 4 modo 3 FAIL sin iniciar', self.output)
        self.assertTrue(self.report(files, b))
        files.pop(a)
        with self.assertRaises(FileNotFoundError):
            self.report(files, b)

    def test_entry(self):
        """Intercepta la recogida y verifica que los ajustes se restauran antes de salir."""
        original = fine_host.ORDER, fine_host.INVERSE, phase_host.schedule

        def run(port, image, out, reader, validate, report):
            order = host.OUTPUTS[out]
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE), (order, '0'*len(order)))
            self.assertEqual(phase_host.schedule(3), [1]*104)
            self.assertIs(reader, host.AngleRecords)
            self.assertIs(report, host.report)
            self.assertEqual(validate(self.files[host.CONTROL]['sessions'][0], 0)['AG1'], 96)
            return 0

        files = self.files.copy()
        with in_memory(files), patch.object(host.follow_host, 'run', side_effect=run) as follow:
            for name in host.OUTPUTS:
                with self.assertRaisesRegex(ValueError, 'sustituir'):
                    host.main(['OFFLINE', host.IMAGE, name])
                saved = files.pop(name)
                self.assertEqual(host.main(['OFFLINE', host.IMAGE, name]), 0)
                files[name] = saved
                self.assertEqual((fine_host.ORDER, fine_host.INVERSE, phase_host.schedule), original)
            for image, name in (('otra.bin', host.CONTROL), ('otra/angle.bin', host.CONTROL),
                                (host.IMAGE, 'otro.json')):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, name])
            files.pop(host.SERIES[0])
            files[host.CONTROL] = files[host.CONTROL] | {'sha256': '0'*64}
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['OFFLINE', host.IMAGE, host.SERIES[0]])
            self.assertEqual(follow.call_count, 3)

    def test_empty_suite(self):
        """El descubrimiento vacio nunca se presenta como una prueba satisfactoria."""
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                metrics.self_test()


if __name__ == '__main__':
    unittest.main()
