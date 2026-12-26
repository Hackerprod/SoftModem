# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ensayos FOCAL de protocolo, historial y lectura fragmentada solo en memoria."""
import base64
from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
from pathlib import Path
import struct
import unittest
from unittest.mock import patch
import zlib

import coast_wire
import fine_host
import focal_host as host
import focal_scope as scope
import focal_wire as wire
import phase_host
import sign_wire
import span_wire
import tide_reader_test as tide

CONTROL, A, B = 'focalcheck.json', 'focal_a.json', 'focal_b.json'
PLAN = {CONTROL: '00', A: '0011', B: '1100'}
BASE = dict(zip(PLAN, tide.PLAN, strict=True))
BINARY = b'imagen sintetica FOCAL'
DIGEST = hashlib.sha256(BINARY).hexdigest()
END = b'F1END count=16 err=0'
ALL = range(104)
CD = tide.CD


def _encode(body):
    """Sella un cuerpo de prueba sin usar funciones de FOCAL."""
    return base64.b64encode(body + struct.pack('<I', zlib.crc32(body)))


def records(index=0, name=A, **kwargs):
    """Construye F1 a partir de las posiciones crudas en C1 e Y1 del generador anterior."""
    kwargs.setdefault('salt', 2800 + 10*list(PLAN).index(name))
    lines = tide.records(index, BASE[name], **kwargs)
    end = lines.index(tide.coast.END)
    c1 = [base64.b64decode(line[3:]) for line in lines[end-96:end]]
    y1 = [span_wire.BODY.unpack(base64.b64decode(line[3:])[:-4]) for line in lines[end+1:end+105]]
    frames = []
    for turn, version in enumerate((4, 132)):
        for group in range(16):
            start = 48*turn + 3*group
            link = zlib.crc32(b''.join(raw[:68] for raw in c1[start:start+3]))
            body = struct.pack('<BBBBI', version, group, 2+index % 2, int(PLAN[name][index]), link)
            for offset in range(6):
                i = 8 + 6*group + offset
                a = y1[i][12]
                b = c1[start+offset//2][8+28*(offset % 2)+22]
                for cfi in (a, b):
                    body += struct.pack('<BhH', 8 | (cfi or 1), 2000+i, 500+i)
            frames.append(b'F1 ' + _encode(body))
    return [*lines[:end+1], *frames, END, *lines[end+1:]]


def replay(lines, index=0, name=A, *, catch=False):
    """Entrega fragmentos al lector real con relojes locales y sin dispositivo."""
    row = dict(index=index+1, mode=2+index % 2, inv=int(PLAN[name][index]),
               status='started', trace=[], ph=[])
    payload = lines if isinstance(lines, bytes) else b'\r\n'.join(lines)+b'\r\n'
    with host.configure(name), tide.Stream(payload) as stream, \
            patch.object(phase_host, 'time', stream), patch.object(sign_wire, 'time', stream):
        reader = host.FocalRecords(CD, row)
        before = reader.cd.records, reader.cd.sweep
        source = fine_host.InversePort(stream) if row['inv'] else stream
        try:
            phase_host.session(source, row, reader)
        except (ValueError, RuntimeError) as exc:
            if not catch:
                raise
            row['status'] = str(exc)
        if (reader.cd.records, reader.cd.sweep) != before or 'records' in vars(reader.cd):
            raise AssertionError('lector local sin restaurar')
    return row


def synthetic(index=0, name=A, **kwargs):
    """Devuelve una fila completa para probar las puertas antes de medir calidad."""
    return replay(records(index, name, **kwargs), index, name)


def _edit(row, group, offset, data, turns=(0, 1)):
    """Actualiza solo las copias indicadas y calcula de nuevo su CRC exterior."""
    packets = row['focal']['packets']
    for turn in turns:
        pos = group + 16*turn
        raw = bytearray(base64.b64decode(packets[pos])[:68])
        raw[offset:offset+len(data)] = data
        packets[pos] = _encode(raw).decode('ascii')


def set_measure(row, i, arm, *, cfi=None, tie=None, merit=None, margin=None):
    """Modifica una medida en las dos rondas sin imponer los criterios del lector."""
    if not 8 <= i < 104 or arm not in ('a', 'b', 'both'):
        raise ValueError('posicion o brazo de prueba invalido')
    group, offset = divmod(i-8, 6)
    raw = base64.b64decode(row['focal']['packets'][group])
    for k, name in enumerate('ab'):
        if arm not in (name, 'both'):
            continue
        pos = 8 + 10*offset + 5*k
        state, value, gap = struct.unpack_from('<BhH', raw, pos)
        if cfi is not None:
            state = (state & ~3) | cfi
        if tie is not None:
            state = (state & ~4) | (int(tie) << 2)
        _edit(row, group, pos, struct.pack('<BhH', state, value if merit is None else merit,
                                           gap if margin is None else margin))
    return row


def documents():
    """Conserva el rechazo del segundo sondeo de B1 y crea diez registros independientes."""
    files = tide.documents()
    veto = files[tide.B]['sessions'][0]
    veto['status'] = 'veto PROBE'
    veto['probe'][1]['alt'] = 250000
    files[host.IMAGE] = BINARY
    for name, plan in PLAN.items():
        rows = [synthetic(i, name) for i in range(len(plan))]
        files[name] = dict(order='23'*(len(plan)//2), sha256=DIGEST, sessions=rows)
    return files


def historical_hashes(files):
    """Sella los documentos TIDE antes de alterar las copias de cada ensayo."""
    encode = tide.coast.previous._encode
    return tide.historical_hashes(files), {
        name: hashlib.sha256(encode(files[name])).hexdigest() for name in tide.PLAN}


@contextmanager
def in_memory(files, hashes=None):
    """Sustituye la lectura y las huellas historicas hasta salir del ensayo."""
    prior, digests = hashes or historical_hashes(files)
    with tide.in_memory(files, prior), patch.object(scope, 'TIDE_JSON', digests):
        yield


class WireTests(unittest.TestCase):
    """Prueba extremos de cuantizacion, orden logico y enlaces por separado."""

    @classmethod
    def setUpClass(cls):
        cls.row = synthetic()

    def test_calendars(self):
        """El resto de la fila coincide con TIDE byte por byte al quitar F1."""
        self.assertEqual(host.OUTPUTS, {CONTROL: '23', A: '2323', B: '2323'})
        self.assertEqual(host.INVERSIONS, PLAN)
        for name, plan in PLAN.items():
            for i in range(len(plan)):
                with self.subTest(name=name, session=i+1):
                    row = synthetic(i, name, salt=2800)
                    before = deepcopy(row)
                    counts = host.validate(row, i, name)
                    self.assertEqual((counts['F1'], counts['C1'], counts['Y1']), (32, 96, 208))
                    self.assertEqual((counts['identidades'], counts['comparaciones']), (16, 80))
                    self.assertEqual(row, before)
                    prior = tide.synthetic(i, BASE[name], salt=2800)
                    self.assertEqual({k: v for k, v in row.items() if k != 'focal'}, prior)
                    values = wire.unpack(row)
                    self.assertEqual(len(values), 96)
                    for ph, (a, b) in enumerate(values, 8):
                        self.assertEqual(a, b)
                        self.assertEqual(a, (2, False, 2000+ph, 500+ph))
                        self.assertIs(type(a.tie), bool)
                        self.assertTrue(all(type(v) is int for v in (a.cfi, a.merit, a.margin)))

    def test_ranges(self):
        """Acepta los extremos incluidos, el empate real y el margen redondeado a cero."""
        row = synthetic(grants=set(ALL)-{12, 13})
        set_measure(row, 8, 'both', merit=-10000, margin=20000)
        set_measure(row, 103, 'both', merit=10000, margin=0, tie=True)
        set_measure(row, 12, 'both', cfi=1, tie=True, merit=0, margin=0)
        set_measure(row, 13, 'both', cfi=3, tie=False, margin=0)
        self.assertEqual(host.validate(row, 0, A)['ausentes'], 2)
        values = wire.unpack(row)
        self.assertEqual(values[0][0], (2, False, -10000, 20000))
        self.assertEqual(values[-1][0], (2, True, 10000, 0))
        self.assertEqual(values[4][0], (1, True, 0, 0))
        self.assertEqual(values[5][0], (3, False, 2013, 0))
        for kw in (dict(cfi=0), dict(merit=-10001), dict(merit=10001), dict(margin=20001),
                   dict(tie=True, margin=1), dict(tie=True, cfi=3, margin=0)):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                wire.unpack(set_measure(deepcopy(row), 12, 'both', **kw))
        for state in (0, 2, 6, 8, 12, 26, 42, 74, 138, 255):
            candidate = deepcopy(row)
            _edit(candidate, 0, 8, bytes([state]))
            with self.subTest(state=state), self.assertRaisesRegex(ValueError, 'estado F1'):
                wire.unpack(candidate)

    def test_equal_starts(self):
        """Exige igualdad en identidades, bloqueos e inicios conservados sin desplazamiento."""
        row = synthetic(locks={9: 0, 10: None, 11: -7, 12: None, 13: None}, accepted=())
        xs = {x.i: x for x in coast_wire.unpack(row)}
        self.assertTrue(xs[8].identity)
        self.assertTrue(xs[10].applied and not xs[10].changed)
        self.assertTrue(xs[11].lock)
        self.assertTrue(xs[12].changed)
        set_measure(row, 12, 'b', merit=-573, margin=0, tie=True)
        self.assertEqual(host.validate(row, 0, A)['F1'], 32)
        self.assertEqual(wire.unpack(row)[4], ((2, False, 2012, 512), (2, True, -573, 0)))
        for i in (8, 10, 11, 103):
            for kw in (dict(merit=-12), dict(margin=0), dict(tie=True, margin=0)):
                with self.subTest(i=i, kw=kw), self.assertRaisesRegex(ValueError, 'igual inicio'):
                    wire.unpack(set_measure(deepcopy(row), i, 'b', **kw))

    def test_missing_grants(self):
        """La mascara no decide CFI cuando falta asignacion y un agotamiento si lo fija."""
        row = synthetic(grants=set(ALL)-{12, 13}, locks={9: -7, **dict.fromkeys(range(10, 18))},
                        secondary={10: 0, 11: 0, 12: 2, 13: 0, 14: 9, 15: 3, 16: 1},
                        masks={10: (2, 2), 11: (2, 7), 13: (0, 1)},
                        allocations={14: (0, 6, 1, 320), 16: (22, 6, 1, 80)})
        for i, arm in ((10, 'b'), (11, 'b'), (12, 'a'), (13, 'both')):
            set_measure(row, i, arm, cfi=3)
        self.assertEqual(host.validate(row, 0, A)['ausentes'], 4)
        pairs = wire.unpack(row)
        self.assertEqual([(a.cfi, b.cfi) for a, b in pairs[2:7]],
                         [(2, 3), (2, 3), (3, 2), (3, 3), (2, 1)])
        for i, arm in ((10, 'a'), (12, 'b'), (14, 'b'), (16, 'a')):
            with self.subTest(i=i, arm=arm), self.assertRaisesRegex(ValueError, 'asignacion'):
                wire.unpack(set_measure(deepcopy(row), i, arm, cfi=3))

    def test_link_rounds(self):
        """Recalcula los 32 enlaces sin compartir la funcion del lector."""
        frames = [base64.b64decode(t) for t in self.row['focal']['packets']]
        c1 = [base64.b64decode(t) for t in self.row['coast']['packets']]
        for pos, raw in enumerate(frames):
            group = c1[3*pos:3*pos+3]
            expected = zlib.crc32(b''.join(packet[:68] for packet in group))
            self.assertEqual(raw[4:8], struct.pack('<I', expected))
            self.assertNotEqual(raw[4:8], frames[pos ^ 16][4:8])
            self.assertEqual(raw[8:68], frames[pos ^ 16][8:68])
            changed = deepcopy(self.row)
            _edit(changed, pos % 16, 4, frames[pos ^ 16][4:8], (pos//16,))
            with self.subTest(pos=pos), self.assertRaisesRegex(ValueError, 'enlace F1'):
                wire.unpack(changed)
        for source in (b''.join(c1[:3]), b''.join(x[:68] for x in reversed(c1[:3])),
                       b''.join(x[1:68] for x in c1[:3]), b''.join(x[:68] for x in c1[:2])):
            changed = deepcopy(self.row)
            _edit(changed, 0, 4, struct.pack('<I', zlib.crc32(source)), (0,))
            with self.assertRaisesRegex(ValueError, 'enlace F1'):
                wire.unpack(changed)
        other = synthetic(salt=2800)
        with self.assertRaisesRegex(ValueError, 'enlace F1'):
            wire.unpack(other | dict(focal=self.row['focal']))

    def test_all_outer_crc_and_headers(self):
        """Un CRC recalculado no excusa una cabecera falsa o medidas distintas."""
        for pos, text in enumerate(self.row['focal']['packets']):
            raw = bytearray(base64.b64decode(text))
            raw[-1] ^= 1
            changed = deepcopy(self.row)
            changed['focal']['packets'][pos] = base64.b64encode(raw).decode('ascii')
            with self.subTest(pos=pos), self.assertRaisesRegex(ValueError, 'CRC F1'):
                wire.unpack(changed)
        for turn in (0, 1):
            for offset in range(4):
                raw = base64.b64decode(self.row['focal']['packets'][16*turn+7])
                changed = deepcopy(self.row)
                _edit(changed, 7, offset, bytes([raw[offset] ^ 1]), (turn,))
                with self.subTest(turn=turn, offset=offset), self.assertRaisesRegex(ValueError, 'orden'):
                    wire.unpack(changed)
            for measure in range(12):
                changed = deepcopy(self.row)
                _edit(changed, 15, 9+5*measure, b'\0\0', (turn,))
                with self.subTest(turn=turn, measure=measure), self.assertRaisesRegex(ValueError, 'copias F1'):
                    wire.unpack(changed)

    def test_saved_format(self):
        """El archivo debe conservar ambos cierres exactos y la lista canonica."""
        saved = self.row['focal']
        packets = saved['packets']
        for altered in (None, [], {}, saved | dict(extra=0), saved | dict(count=True),
                        saved | dict(count=16.0), saved | dict(err=False), saved | dict(err=1),
                        saved | dict(packets=tuple(packets)), saved | dict(packets=packets[:-1]),
                        saved | dict(packets=packets+packets[:1])):
            with self.assertRaises(ValueError):
                wire.unpack(self.row | dict(focal=altered))
        for bad in (None, 0, [], packets[0]+'=', packets[0][:-1], '\xe9'+packets[0][1:],
                    packets[0][:-1]+'=', ' '+packets[0][1:], packets[1]):
            changed = saved | dict(packets=[bad, *packets[1:]])
            with self.assertRaises(ValueError):
                wire.unpack(self.row | dict(focal=changed))
        for key in ('focal', 'coast', 'transport', 'mode', 'inv'):
            with self.subTest(key=key), self.assertRaises(ValueError):
                host.validate({k: v for k, v in self.row.items() if k != key}, 0, A)
        with self.assertRaises(ValueError):
            host.validate(self.row | dict(unknown=1), 0, A)


class ReaderTests(unittest.TestCase):
    """Ensaya la secuencia de lineas y el diagnostico sin abrir puerto ni archivos."""

    @classmethod
    def setUpClass(cls):
        cls.lines = records()
        cls.first = cls.lines.index(tide.coast.END)+1
        cls.end = cls.lines.index(END)

    def before_y1(self, lines):
        """El primer rechazo debe preceder incluso a la primera copia Y1 danada."""
        row = replay(lines, catch=True)
        self.assertNotEqual(row['status'], 'complete')
        self.assertEqual(row['transport'], dict(packets=[], count=None, err=None,
                                                damaged=0, missing=[[], []]))
        with self.assertRaises(ValueError):
            host.validate(row, 0, A)
        return row

    def test_no_omissions(self):
        """Una sola perdida, duplicacion o alteracion de orden veta las dos rondas."""
        lines = self.lines
        for pos in range(self.first, self.end):
            with self.subTest(pos=pos, case='ausente'):
                self.before_y1(lines[:pos]+lines[pos+1:])
            with self.subTest(pos=pos, case='duplicado'):
                self.before_y1(lines[:pos+1]+lines[pos:])
            if pos+1 < self.end:
                with self.subTest(pos=pos, case='desorden'):
                    self.before_y1(lines[:pos]+[lines[pos+1], lines[pos]]+lines[pos+2:])
        self.before_y1(lines[:self.first]+lines[self.end+1:])
        self.before_y1(lines[:self.end]+lines[self.end+1:])
        self.before_y1(lines[:self.end+1]+lines[self.end:])

    def test_early_y1(self):
        """El filtro que precede al lector Y1 se aplica tambien a Y1END y lineas invalidas."""
        lines = self.lines
        for pos in (self.first-20, self.first-1, self.first, self.first+17, self.end):
            for event in (lines[self.end+1], b'Y1 x', b' Y1 x', b'Y1END count=0 err=0'):
                with self.subTest(pos=pos, tag=event[:5]):
                    row = self.before_y1(lines[:pos]+[event]+lines[pos:])
                    self.assertIn('F1END', row['status'])
        for pos in (self.first-10, self.first-1):
            row = self.before_y1(lines[:pos]+[lines[self.first]]+lines[pos:])
            self.assertIn('C1', row['status'])
        for pos in (self.end+2, self.end+105):
            row = replay(lines[:pos]+[lines[self.first]]+lines[pos:], catch=True)
            self.assertIn('F1 tras el inicio', row['status'])
            self.assertEqual(len(row['transport']['packets']), pos-self.end-1)

    def test_packet_rejections(self):
        """La integridad de F1 se verifica al leer y al volver a abrir el documento."""
        lines = self.lines
        for pos in (self.first, self.first+15, self.first+16, self.end-1):
            source = lines[pos]
            raw = base64.b64decode(source[3:])
            broken = [b' '+source, source+b' ', source+b'\r', source[:-1], source[:-1]+b'=',
                      source[:-1]+b'!', b'F1 '+base64.b64encode(raw[:-1]+bytes([raw[-1] ^ 1]))]
            for loc, mask in ((0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (8, 8)):
                body = bytearray(raw[:-4])
                body[loc] ^= mask
                broken.append(b'F1 '+_encode(body))
            for i, packet in enumerate(broken):
                with self.subTest(pos=pos, case=i):
                    row = self.before_y1(lines[:pos]+[packet]+lines[pos+1:])
                    self.assertEqual(len(row['focal']['packets']), pos-self.first)
                    self.assertNotIn('diagnostic', row)
        pos = self.end-1
        raw = bytearray(base64.b64decode(lines[pos][3:])[:-4])
        raw[9] ^= 1
        row = self.before_y1(lines[:pos]+[b'F1 '+_encode(raw)]+lines[pos+1:])
        self.assertIn('copias F1', row['status'])

    def test_closures(self):
        """Rechaza cierres incompletos, desplazados, con error o con contadores ambiguos."""
        lines = self.lines
        for bad in (b'F1END', b' '+END, END+b' ', END+b'\r', b'F1END count=016 err=0',
                    b'F1END count=16 err=00', b'F1END count=16 err=1', b'F1END count=32 err=0',
                    b'F1END count=15 err=0', b'F1END count=16 err=-1', b'F1END count=16 err=0 x=1'):
            with self.subTest(closure=bad):
                self.before_y1(lines[:self.end]+[bad]+lines[self.end+1:])
        for bad in (b'C1END count=47 err=0', b'C1END count=48 err=1'):
            self.before_y1(lines[:self.first-1]+[bad]+lines[self.first:])
        self.before_y1(lines[:self.first-2]+lines[self.first-1:])
        # Los danos posteriores a F1 siguen siendo competencia del lector de TIDE.
        row = replay(lines[:self.end+2]+[b'Y1 x']+lines[self.end+3:])
        self.assertEqual(row['transport']['damaged'], 1)
        with self.assertRaisesRegex(ValueError, 'rondas Y1'):
            host.validate(row, 0, A)

    def test_diagnostic(self):
        """Solo se conservan la clase y los conteos permitidos por el diagnostico de TIDE."""
        for pos, probe, c1, y1 in ((self.first-99, 2, 0, 0), (self.first-50, 4, 47, 0),
                                   (self.first+5, 4, 96, 0), (self.end+108, 4, 96, 107)):
            for event, kind in ((b'', 'vacia'), (b'   ', 'espacios'), (b'\t', 'control'),
                                (b'\x00\xff', 'no_ascii'), (b'linea de ensayo', 'imprimible')):
                with self.subTest(pos=pos, kind=kind):
                    row = replay(self.lines[:pos]+[event]+self.lines[pos:], catch=True)
                    self.assertEqual(row['status'], tide.REJECTED)
                    self.assertEqual(row['diagnostic'], dict(kind=kind, start_ms=1000,
                                                             records_ms=750, probe=probe, c1=c1, y1=y1))
                    host.check_diagnostic(row)
                    with self.assertRaises(ValueError):
                        host.validate(row, 0, A)
                    with self.assertRaises(ValueError):
                        host.check_diagnostic(row | dict(diagnostic=row['diagnostic'] | dict(f1=0)))

    def test_abandoned_generator(self):
        """Cerrar durante un evento deja intacto el lector de otro reinicio."""
        first, second = [host.FocalRecords(CD, dict(mode=m)) for m in (2, 3)]
        original, other = [(r.cd.records, r.cd.sweep) for r in (first, second)]
        with tide.Stream(b'ERR\n') as stream, patch.object(phase_host, 'time', stream), \
                patch.object(sign_wire, 'time', stream):
            source = first.records(stream, stream.monotonic())
            try:
                self.assertEqual(next(source), b'ERR')
                self.assertEqual((second.cd.records, second.cd.sweep), other)
            finally:
                source.close()
        self.assertEqual((first.cd.records, first.cd.sweep), original)
        self.assertNotIn('records', vars(first.cd))
        self.assertNotIn('diagnostic', first.row)


class SeriesTests(unittest.TestCase):
    """Comprueba la reserva y los estados de salida con todos los documentos en memoria."""

    @classmethod
    def setUpClass(cls):
        cls.files = documents()
        cls.hashes = historical_hashes(cls.files)

    def test_history(self):
        """El control y ambos bloques TIDE aportan diez reservas aun con el veto de B1."""
        self.assertEqual(scope.HISTORY, {96: 95, 104: 45})
        self.assertEqual(set(scope.TIDE_JSON), set(tide.PLAN))
        with in_memory(self.files, self.hashes):
            seen = host.history(CONTROL)
            self.assertEqual({k: len(v) for k, v in seen.items()}, scope.HISTORY)
            self.assertEqual(host.pin_image(CONTROL), DIGEST)
            self.assertEqual(host.IMAGE, 'focal.bin')
            self.assertEqual(self.files[tide.B]['sessions'][0]['status'], 'veto PROBE')
        for name in tide.PLAN:
            altered = tide.coast.previous._encode(self.files[name])+b' '
            with self.subTest(name=name), in_memory(self.files | {name: altered}, self.hashes), \
                    self.assertRaisesRegex(ValueError, 'SHA256'):
                host.history(CONTROL)
        prior = self.files[tide.B]['sessions'][0]
        for key, value in (('index', 2), ('mode', 3), ('inv', 0), ('status', 'complete'),
                           ('probe', list(reversed(prior['probe']))), ('coast', {})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                scope._check_veto(prior | {key: value})

    def test_reserved_even_on_veto(self):
        """Un prefijo de 96 posiciones ya basta aunque cambie la ultima de las 104."""
        for source, target, i in ((tide.B, CONTROL, 0), (CONTROL, A, 0), (A, B, 2)):
            files = self.files | {name: deepcopy(self.files[name]) for name in (source, target)}
            previous = files[source]['sessions'][i]
            offsets = {p['i']: p['offset'] for p in previous['ph']}
            copy = synthetic(0, target, offsets=offsets, locks={103: 1})
            host.validate(copy, 0, target)
            old, new = (row['transport']['packets'] for row in (previous, copy))
            self.assertEqual(old[:96], new[:96])
            self.assertNotEqual(old[103], new[103])
            files[target]['sessions'][0] = copy
            if source == A:
                previous['status'] = 'vetado'
                previous['transport']['packets'] = old[104:200]
            with self.subTest(source=source), in_memory(files, self.hashes):
                self.assertEqual(scope.read_series(target)[1], {0: 'barrido Y1 ya utilizado'})

    def test_controls_and_blocks(self):
        """Un solo control ausente o vetado cierra el paso y un fallo de A no sustituye B."""
        control = self.files[CONTROL]
        for i, name in enumerate((A, B)):
            rows = deepcopy(control['sessions'])
            rows[i]['focal']['err'] = 1
            files = self.files | {CONTROL: control | dict(sessions=rows)}
            files.pop(name)
            with self.subTest(name=name), in_memory(files, self.hashes), patch.object(phase_host, 'run') as run:
                with self.assertRaisesRegex(ValueError, 'control tecnico FOCAL'):
                    host.main(['OFFLINE', host.IMAGE, name])
                run.assert_not_called()
        missing = control | dict(sessions=control['sessions'][:1])
        with in_memory(self.files | {CONTROL: missing}, self.hashes), self.assertRaises(ValueError):
            host.check_control(B)
        files = self.files | {A: deepcopy(self.files[A])}
        files[A]['sessions'][0]['focal']['packets'].pop()
        files[A]['sessions'].pop()
        with in_memory(files, self.hashes):
            blocks, ok = scope.evaluate(B)
            self.assertIs(ok, False)
            self.assertEqual(blocks[0][1], {0: 'rondas F1 incompletas', 3: 'sin iniciar'})
            self.assertEqual(blocks[1][1], {})
            self.assertEqual([d for d, _ in blocks], [files[A], files[B]])
            with redirect_stdout(StringIO()):
                self.assertEqual(host.report(A), 2)
                self.assertEqual(host.report(B), 0)
        with in_memory(self.files, self.hashes):
            self.assertIs(scope.evaluate(B)[1], True)
            with self.assertRaises(ValueError):
                scope.evaluate(A)

    def test_file_identity(self):
        """Rechaza imagen anterior, copia cambiada, orden falso o claves JSON repetidas."""
        with in_memory(self.files, self.hashes), host.scope():
            self.assertEqual(host.pin_image(CONTROL), DIGEST)
            with in_memory(self.files | {host.IMAGE: BINARY+b'!'}, self.hashes), \
                    self.assertRaisesRegex(ValueError, 'cambio de archivo'):
                host.pin_image(A)
        for image in (b'', tide.coast.BINARY, tide.coast.previous.BINARY, b'otra imagen'):
            with self.subTest(image=image), in_memory(self.files | {host.IMAGE: image}, self.hashes), \
                    self.assertRaises(ValueError):
                scope.load(CONTROL)
        data = self.files[A]
        duplicate = b'{"order":"2323",'+tide.coast.previous._encode(data)[1:]
        for change in (duplicate, data | dict(order='3232'), data | dict(sha256='0'*64),
                       data | dict(sessions=data['sessions']*2), data | dict(unknown=0)):
            with in_memory(self.files | {A: change}, self.hashes), self.assertRaises(ValueError):
                scope.load(A)
        for field, value in (('index', 0), ('mode', 3), ('inv', 1)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                host.validate(data['sessions'][0] | {field: value}, 0, A)

    def test_entry_point(self):
        """Ejercita el plan instalado por el CLI con fragmentos previamente construidos."""
        before = tide.coast.previous.state()
        files = self.files.copy()
        fragments = {(name, i): b'\n'.join(records(i, name))+b'\n'
                     for name, plan in PLAN.items() for i in range(len(plan))}

        def measure(port, image, name, order):
            self.assertEqual((port, image, order), ('OFFLINE', host.IMAGE, host.OUTPUTS[name]))
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE), (order, PLAN[name]))
            self.assertIs(phase_host.report, host.report)
            for i, mode in enumerate(order):
                row = dict(index=i+1, mode=int(mode), status='started', trace=[], ph=[])
                with tide.Stream(fragments[name, i]) as stream, patch.object(phase_host, 'time', stream), \
                        patch.object(sign_wire, 'time', stream):
                    phase_host.session(stream, row, CD)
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
                self.assertEqual(tide.coast.previous.state(), before)
            files.pop(B)
            for image, name in (('otra/focal.bin', B), ('coast.bin', B), (host.IMAGE, tide.A)):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, name])
            run.side_effect = RuntimeError('interrupcion sintetica')
            with self.assertRaisesRegex(RuntimeError, 'interrupcion'):
                host.main(['OFFLINE', host.IMAGE, B])
            files.pop(A)
            with self.assertRaises(FileNotFoundError):
                host.main(['OFFLINE', host.IMAGE, B])
            self.assertEqual(run.call_count, 4)
        self.assertEqual(tide.coast.previous.state(), before)
        self.assertIsNone(tide.coast.scope._pins)

    def test_exclusive_output(self):
        """La aparicion concurrente del archivo de salida debe impedir abrir el puerto."""
        files = self.files.copy()
        files.pop(CONTROL)
        with in_memory(files, self.hashes), patch.dict('sys.modules', collect_dual=CD), \
                patch.object(Path, 'open', autospec=True, side_effect=FileExistsError) as create, \
                patch.object(CD.serial, 'Serial', create=True) as port:
            with self.assertRaises(FileExistsError):
                host.main(['OFFLINE', host.IMAGE, CONTROL])
            create.assert_called_once_with(Path(CONTROL), 'x')
            port.assert_not_called()


if __name__ == '__main__':
    unittest.main()
