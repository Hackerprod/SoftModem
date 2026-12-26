# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba TIDE frente al lector original con relojes y documentos solo en memoria."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

import coast_reader_test as coast
import fine_host
import phase_host
import sign_wire
import tide_host as host
import tide_scope as scope

CONTROL, A, B = 'tidecheck.json', 'tide_a.json', 'tide_b.json'
PLAN = {CONTROL: '00', A: '0011', B: '1100'}
BASE = dict(zip(PLAN, coast.PLAN, strict=True))
REJECTED = 'paquete incompatible con COAST'
CD = coast.old.base.cd


class Stream(coast.old.base.SyntheticStream):
    """Simula por separado el arranque, la escritura y la entrega de fragmentos."""

    now = 100.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        pass

    def readline(self, *args):
        self.now = 100.125
        return super().readline(*args)

    def write(self, data):
        self.now = 100.25
        return super().write(data)

    def read(self, size=-1):
        if self.tell() == len(self.getvalue()):
            # Sin LF se agota el reloj del lector sin hacer una espera real.
            self.now = 191.0
            return b''
        self.now = 101.0
        return super().read(size)


def replay(factory, payload, index=0):
    """Devuelve la misma excepcion y la fila parcial tal como las veria el recolector."""
    row = dict(mode=2+index, inv=0, index=index+1, trace=[], ph=[], status='started')
    with coast.host.configure(coast.CONTROL), Stream(payload) as stream, \
            patch.object(phase_host, 'time', stream), patch.object(sign_wire, 'time', stream):
        reader = factory(CD, row)
        original = reader.cd.records
        error = None
        try:
            phase_host.session(stream, row, reader)
        except (ValueError, RuntimeError) as exc:
            row['status'] = str(exc)
            error = exc.with_traceback(None)
        if reader.cd.records != original or 'records' in vars(reader.cd):
            raise AssertionError('no se restauro el lector local')
    return row, error


def records(index=0, name=A, **kwargs):
    """Distingue las diez entradas nuevas del historial sin cambiar su plan."""
    kwargs.setdefault('salt', 2700 + 10*list(PLAN).index(name))
    return coast.records(index, BASE[name], **kwargs)


def synthetic(index=0, name=A, **kwargs):
    """Usa COAST como referencia independiente del observador de TIDE."""
    return coast.replay(records(index, name, **kwargs), index, BASE[name])


def documents():
    """Reproduce un unico control COAST integro y dos controles nuevos independientes."""
    files = coast.documents()
    for name in coast.host.SERIES:
        files.pop(name)
    # Esta entrada de prueba solo reproduce el estado del rechazo, cuya linea se desconoce.
    rejected, _ = replay(coast.host.CoastRecords, b'CHECK ok=1\nREADY\n?\n', 1)
    rejected['seconds'] = 3.10
    files[coast.CONTROL]['sessions'][1] = rejected
    for name, plan in PLAN.items():
        rows = [synthetic(i, name) for i in range(len(plan))]
        files[name] = dict(order='23'*(len(plan)//2), sha256=coast.DIGEST, sessions=rows)
    return files


def historical_hashes(files):
    """Fija el contenido del banco antes de las mutaciones de cada prueba."""
    raw = coast.previous._encode(files[coast.CONTROL])
    return coast.historical_hashes(files), hashlib.sha256(raw).hexdigest()


@contextmanager
def in_memory(files, hashes=None):
    """El sistema de archivos y las huellas sinteticas se restauran al salir."""
    paced, control = hashes or historical_hashes(files)
    with coast.in_memory(files, paced), patch.object(scope, 'COAST_BIN', coast.DIGEST), \
            patch.object(scope, 'COAST_JSON', control):
        yield


class ObserverTests(unittest.TestCase):
    """Compara el resultado completo y los vetos del mismo flujo de bytes."""

    @classmethod
    def setUpClass(cls):
        cls.lines = records(0, CONTROL)
        cls.start = cls.lines.index(b'READY')+1

    def compare(self, payload, kind=None, counts=(0, 0, 0)):
        """Una unica anotacion cerrada distingue las dos filas en el veto previsto."""
        reference, before = replay(coast.host.CoastRecords, payload)
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            row, after = replay(host.TideRecords, payload)
        self.assertEqual((out.getvalue(), err.getvalue()), ('', ''))
        self.assertIs(type(after), type(before))
        if before is not None:
            self.assertEqual(after.args, before.args)
        if kind is not None:
            self.assertIs(type(after), ValueError)
            self.assertEqual(after.args, (REJECTED,))
            probe, c1, y1 = counts
            expected = dict(kind=kind, start_ms=1000, records_ms=750, probe=probe, c1=c1, y1=y1)
            self.assertEqual(row['diagnostic'], expected)
            self.assertTrue(all(type(row['diagnostic'][k]) is int for k in expected if k != 'kind'))
            scope.check_diagnostic(row)
            reference['diagnostic'] = expected
        self.assertEqual(row, reference)
        return row

    def test_categories(self):
        """Los espacios son solo 0x20. Un byte no ASCII prevalece sobre cualquier control."""
        boot = b'\r\n'.join(self.lines[:self.start])+b'\r\n'
        for line, kind in ((b'', 'vacia'), (b' ', 'espacios'), (b'   ', 'espacios'),
                           (b'\t', 'control'), (b' \t ', 'control'), (b'\x7f', 'control'),
                           (b'x\x00', 'control'), (b'\r', 'control'), (b'\x1f', 'control'),
                           (b'\x80', 'no_ascii'), (b'\x00\xff', 'no_ascii'),
                           (b' !~ ', 'imprimible'), (b'prueba sintetica', 'imprimible')):
            with self.subTest(line=line):
                self.compare(boot+line+b'\r\n', kind)

    def test_fragment_boundaries(self):
        """Prueba cortes antes y despues del CR y del LF sin otra linea posterior."""
        boot = b'CHECK ok=1\nREADY\n'
        chunk = Stream(b'').in_waiting
        for size in (chunk-2, chunk-1, chunk, 2*chunk+1):
            with self.subTest(size=size):
                self.compare(boot+b'Z'*size+b'\r\n', 'imprimible')
        incomplete = self.compare(boot+b'Z'*chunk+b'\r')
        self.assertNotEqual(incomplete['status'], REJECTED)
        self.assertNotIn('diagnostic', incomplete)

    def test_position_and_counts(self):
        """Los contadores se toman al primer fallo aunque haya datos validos pendientes."""
        first_c1 = self.lines.index(coast.END)-96
        first_y1 = self.lines.index(coast.END)+1
        for at, counts in ((self.start+2, (2, 0, 0)), (first_c1+49, (4, 49, 0)),
                           (first_y1, (4, 96, 0)), (first_y1+107, (4, 96, 107)),
                           (first_y1+208, (4, 96, 208))):
            with self.subTest(at=at):
                stream = [*self.lines[:at], b'linea de prueba', *self.lines[at:]]
                self.compare(b'\n'.join(stream)+b'\n', 'imprimible', counts)

    def test_original_exception(self):
        """La excepcion conserva identidad y argumentos. No basta compartir un prefijo."""
        for args in ((REJECTED,), (REJECTED+' ',), (REJECTED, 1), ('otro veto',)):
            veto = ValueError(*args)
            with self.subTest(args=args), patch.object(coast.host, 'require', side_effect=veto):
                row, caught = replay(host.TideRecords, b'CHECK ok=1\nREADY\n?\n')
                self.assertIs(caught, veto)
                self.assertEqual(caught.args, args)
                self.assertEqual('diagnostic' in row, args == (REJECTED,))

    def test_other_errors_and_success(self):
        """Los lectores intermedios y el final del camino valido mantienen sus decisiones."""
        for line in (b'C1 x', b'PROBE xx', b'Y1END ?', b'ERR', b'READY'):
            with self.subTest(line=line):
                row = self.compare(b'CHECK ok=1\nREADY\n'+line+b'\n')
                self.assertNotIn(row['status'], (REJECTED, 'complete'))
        row = self.compare(b'\r\n'.join(self.lines)+b'\r\n')
        self.assertEqual(row['status'], 'complete')
        self.assertEqual(host.validate(row, 0, CONTROL)['Y1'], 208)

    def test_generator_close(self):
        """Un consumidor puede abandonar la lectura sin afectar al siguiente reinicio."""
        first, second = [host.TideRecords(CD, dict(mode=m)) for m in (2, 3)]
        original, other = first.cd.records, second.cd.records
        with Stream(b'ERR\n') as stream, patch.object(phase_host, 'time', stream), \
                patch.object(sign_wire, 'time', stream):
            source = first.records(stream, stream.monotonic())
            try:
                self.assertEqual(next(source), b'ERR')
                self.assertEqual(second.cd.records, other)
                self.assertNotIn('records', vars(second.cd))
            finally:
                source.close()
        self.assertEqual(first.cd.records, original)
        self.assertNotIn('records', vars(first.cd))
        self.assertNotIn('diagnostic', first.row)
        self.assertNotIn('diagnostic', second.row)

    def test_diagnostic_schema(self):
        """Una categoria valida sigue vetada. Ningun texto ni dato adicional es admisible."""
        row, _ = replay(host.TideRecords, b'CHECK ok=1\nREADY\n?\n')
        detail = row['diagnostic']
        for change in (dict(kind='otro'), dict(text='x'), dict(prefix='x'), dict(hash='x'),
                       dict(start_ms=-1), dict(records_ms=1001), dict(records_ms=750.0),
                       dict(c1=1), dict(probe=False), dict(y1=1)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                scope.check_diagnostic(row | dict(diagnostic=detail | change))
        for candidate in (row, synthetic(0, CONTROL) | dict(diagnostic=detail)):
            with self.assertRaises(ValueError):
                host.validate(candidate, 0, CONTROL)
        for candidate in (row | dict(status='otro'), row | dict(diagnostic=None),
                          {k: v for k, v in row.items() if k != 'diagnostic'}):
            with self.assertRaises(ValueError):
                scope.check_diagnostic(candidate)


class SeriesTests(unittest.TestCase):
    """Fija el historial de prueba antes de alterar las copias de trabajo."""

    @classmethod
    def setUpClass(cls):
        cls.files = documents()
        cls.hashes = historical_hashes(cls.files)

    def test_frozen_history(self):
        """Las huellas del protocolo y los dos estados de COAST son independientes."""
        self.assertEqual(scope.COAST_BIN, '9f019822c203888895d8042c0adb9abf4ab6064f39b391c8d1b3d76915e6fc8a')
        self.assertEqual(scope.COAST_JSON, 'deacd973de07a20b2439267aae75731fd17994a3e9c53e0a5ce1366901b533a2')
        with in_memory(self.files, self.hashes):
            data, invalid = coast.scope.read_series(coast.CONTROL)
            self.assertEqual(invalid, {1: 'reinicio incompleto'})
            self.assertEqual(data['sessions'][1]['status'], REJECTED)
            seen = host.history(CONTROL)
            self.assertEqual({k: len(v) for k, v in seen.items()}, {96: 85, 104: 35})
            self.assertEqual(host.pin_image(A), coast.DIGEST)
        for name in (coast.CONTROL, host.IMAGE):
            altered = coast.previous._encode(self.files[name])+b' '
            with self.subTest(name=name), in_memory(self.files | {name: altered}, self.hashes), \
                    self.assertRaisesRegex(ValueError, 'SHA256'):
                host.history(CONTROL)

    def test_history_pattern(self):
        """Incluso un documento resellado debe reproducir el veto y los paquetes ausentes."""
        original = self.files[coast.CONTROL]
        first, second = original['sessions']
        changes = (dict(status='complete'), dict(index=1), dict(check=1), dict(mode=2),
                   dict(inv=False), dict(plan=0), dict(seconds=3.11), dict(diagnostic={}),
                   dict(probe=[{}]), dict(ph=[{}]), dict(coast=first['coast']),
                   dict(transport=first['transport']))
        for change in changes:
            data = original | dict(sessions=[first, second | change])
            with self.subTest(field=next(iter(change))), self.assertRaises(ValueError):
                scope._check_prior(data, {1: 'reinicio incompleto'})
        for invalid in ({}, {0: 'reinicio incompleto'}, {0: 'veto', 1: 'reinicio incompleto'}):
            with self.assertRaises(ValueError):
                scope._check_prior(original, invalid)

    def test_schedule(self):
        """Se mantienen orden e inversion en cada posicion y los controles no votan."""
        self.assertEqual(host.IMAGE, 'coast.bin')
        self.assertEqual(host.INVERSIONS, PLAN)
        self.assertEqual(host.OUTPUTS, {CONTROL: '23', A: '2323', B: '2323'})
        with in_memory(self.files, self.hashes):
            blocks, ok = scope.evaluate(B)
            self.assertIs(ok, True)
            self.assertEqual([d for d, _ in blocks], [self.files[A], self.files[B]])
        for name, inv in PLAN.items():
            data = self.files[name]
            for i, row in enumerate(data['sessions']):
                self.assertEqual((row['index'], row['mode'], row['inv']), (i+1, 2+i % 2, int(inv[i])))
                for field, value in (('index', 0), ('mode', 5-row['mode']), ('inv', 1-row['inv'])):
                    with self.subTest(name=name, i=i, field=field), self.assertRaises(ValueError):
                        host.validate(row | {field: value}, i, name)
            for change in (dict(order=data['order'][::-1]), dict(sha256='0'*64)):
                with in_memory(self.files | {name: data | change}, self.hashes), self.assertRaises(ValueError):
                    scope.load(name)

    def test_reserved_prefixes(self):
        """Cambia PH103 de forma valida. El veto solo puede deberse al prefijo de 96."""
        for source, target, i, j in ((coast.CONTROL, CONTROL, 0, 0), (CONTROL, A, 0, 0),
                                     (A, B, 2, 0), (B, B, 1, 3)):
            files = self.files | {name: deepcopy(self.files[name]) for name in {source, target}}
            original = files[source]['sessions'][i]
            offsets = {p['i']: p['offset'] for p in original['ph']}
            copy = synthetic(j, target, offsets=offsets, locks={103: 1})
            host.validate(copy, j, target)
            old, new = (row['transport']['packets'] for row in (original, copy))
            self.assertEqual(old[:96], new[:96])
            self.assertNotEqual(old[103], new[103])
            files[target]['sessions'][j] = copy
            if source == A:
                # Aun vetada, la segunda ronda parcial de A conserva su prefijo.
                original['status'] = 'vetado'
                original['transport']['packets'] = old[104:200]
            with self.subTest(source=source, target=target), in_memory(files, self.hashes):
                self.assertEqual(scope.read_series(target)[1], {j: 'barrido Y1 ya utilizado'})

    def test_both_controls_required(self):
        """Sin dos controles validos no hay apertura. Una fila con diagnostico no se admite."""
        data = self.files[CONTROL]
        for i, name in enumerate((A, B)):
            veto, _ = replay(host.TideRecords, b'CHECK ok=1\nREADY\n?\n', index=i)
            rows = data['sessions'].copy()
            rows[i] = veto
            files = self.files | {CONTROL: data | dict(sessions=rows)}
            files.pop(name)
            with self.subTest(index=i), in_memory(files, self.hashes), patch.object(phase_host, 'run') as run:
                self.assertEqual(scope.read_series(CONTROL)[1], {i: 'reinicio incompleto'})
                with self.assertRaisesRegex(ValueError, 'control tecnico TIDE'):
                    host.main(['OFFLINE', host.IMAGE, name])
                run.assert_not_called()
        files = self.files | {CONTROL: data | dict(sessions=data['sessions'][:1])}
        with in_memory(files, self.hashes), self.assertRaisesRegex(ValueError, 'control tecnico TIDE'):
            scope.check_control(A)

    def test_entry(self):
        """Entrega cada fragmento al lector instalado por el programa, sin abrir un puerto."""
        before = coast.previous.state()
        files = self.files.copy()
        # Generar antes de instalar el lector para que el banco use su propia referencia.
        fragments = {(name, i): b'\r\n'.join(records(i, name))+b'\r\n'
                     for name, plan in PLAN.items() for i in range(len(plan))}

        def measure(port, image, name, order):
            self.assertEqual((port, image, order), ('OFFLINE', host.IMAGE, host.OUTPUTS[name]))
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE), (order, PLAN[name]))
            self.assertIs(phase_host.report, host.report)
            for i, mode in enumerate(order):
                row = dict(index=i+1, mode=int(mode), status='started', trace=[], ph=[])
                with Stream(fragments[name, i]) as stream, patch.object(phase_host, 'time', stream), \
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
                self.assertEqual(coast.previous.state(), before)
            self.assertEqual(run.call_count, 3)
            files.pop(B)
            for image, name in (('otra/coast.bin', B), ('tide.bin', B), (host.IMAGE, coast.CONTROL)):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, name])
            run.side_effect = RuntimeError('interrupcion simulada')
            files[A] = files[A] | dict(sessions=[{}])
            with self.assertRaisesRegex(RuntimeError, 'interrupcion'):
                host.main(['OFFLINE', host.IMAGE, B])
            files.pop(A)
            with self.assertRaises(FileNotFoundError):
                host.main(['OFFLINE', host.IMAGE, B])
            self.assertEqual(run.call_count, 4)
        self.assertEqual(coast.previous.state(), before)
        self.assertIsNone(coast.scope._pins)

    def test_exclusive_creation(self):
        """Simula una salida creada despues de comprobar su ausencia y antes de abrirla."""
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
