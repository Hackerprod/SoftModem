# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ensayos MIDPOINT con lineas, imagen y archivos solo en memoria."""
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
import hashlib
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

from angle_reader_test import in_memory
import balance_reader_test as base
import fine_host
import hold_host
import midpoint_host as host
import midpoint_metrics as metrics
import midpoint_scope
from midpoint_host import CONTROL, SERIES
import phase_host
import reusehold_host
import span_wire
import twin_host
import twin_metrics
import twin_reader_test as old
from twin_reader_test import ALL, DIGEST, change, edit
import twin_sessions
import twin_wire as wire

A, B = SERIES
PLAN = {CONTROL: '00', A: '0011', B: '1100'}
BASE = dict(zip(PLAN, old.PLAN, strict=True))


def records(index=0, name=A, **kwargs):
    """Genera ambas rondas con un adelanto distinto del de los archivos previos."""
    kwargs.setdefault('salt', 2700 + 10*list(PLAN).index(name))
    return old.records(index, BASE[name], **kwargs)


def replay(lines, index=0, name=A):
    """Entrega fragmentos al lector real sin abrir dispositivos ni activar esperas."""
    row = dict(mode=2+index % 2, inv=int(PLAN[name][index]), index=index+1,
               trace=[], ph=[], status='started')
    with host.configure(name), base.SyntheticStream(b'\r\n'.join(lines)+b'\r\n') as stream, \
            patch.object(phase_host, 'time', old.clock()):
        source = fine_host.InversePort(stream) if row['inv'] else stream
        phase_host.session(source, row, host.MidpointRecords(base.cd, row))
    return row


def synthetic(index=0, name=A, **kwargs):
    """Crea en memoria un solo reinicio con los indices originales."""
    return replay(records(index, name, **kwargs), index, name)


def documents():
    """Los 72 antecedentes incluyen el primer control TWIN tecnicamente vetado."""
    files = old.gain.angle.documents()
    files['gaincheck.json'] = dict(order='23', sha256=DIGEST,
                                   sessions=[old.gain.synthetic(i, 'gaincheck.json') for i in range(2)])
    twin_rows = [synthetic(i, CONTROL, salt=4700) for i in range(2)]
    twin_rows[0]['status'] = 'veto sintetico'
    twin_rows[0]['twin']['err'] = 3
    files['twincheck.json'] = dict(order='23', sha256=DIGEST, sessions=twin_rows)
    for name, inv in PLAN.items():
        rows = [synthetic(i, name) for i in range(len(inv))]
        files[name] = dict(order='23'*(len(inv)//2), sha256=DIGEST, sessions=rows)
    return files


class GeometryTests(unittest.TestCase):
    """Usa cocientes exactos independientes para verificar las dos rejillas."""

    @classmethod
    def setUpClass(cls):
        cls.row = synthetic(offsets={i: 2850 for i in ALL})

    def test_units_and_rounding(self):
        """Verifica todos los offsets admisibles y las unidades del reloj y banco."""
        self.assertEqual(host.advance(), 2850)
        for k, v in (('RAW_SAMPLES', 16379), ('CPU_MHZ', 160), ('INPUT_PER_US', 20), ('SUBFRAME', 15361)):
            with self.subTest(k=k), patch.object(midpoint_scope, k, v), self.assertRaises(ValueError):
                host.advance()
        for offset in range(2851):
            w = host.window(self.row['ph'][0] | dict(offset=offset))
            self.assertEqual(w.nominal, round(Fraction(offset*15360, 240000)))
            self.assertEqual(w.latency, 2850-offset)
            self.assertFalse(w.issues)

    def test_full_prefix_and_neighbor(self):
        """Una FFT con la primera muestra dentro aun puede haber perdido su prefijo."""
        limits = {-80: (-84, 15916), -1: (-2, 15998), 0: (0, 15999), 182: (189, 16189),
                  361: (376, 16375), 364: (379, 16379), 365: (380, 16380), 366: (381, 16381)}
        for start in range(-218, 583):
            w = host.window(self.row['ph'][0] | dict(cp=start-182))
            self.assertEqual(w.start, start)
            self.assertEqual(w.left, Fraction(start*16000, 15360).__floor__())
            self.assertEqual(w.last, Fraction((start+15359)*16000, 15360).__ceil__())
            self.assertEqual(w.right, 16379-w.last)
            self.assertEqual(not w.issues, 0 <= start <= 364)
            if start in limits:
                self.assertEqual((w.left, w.last), limits[start])
            if start == -80:
                self.assertEqual((w.first_fft, w.issues), (0, ('prefijo izquierdo',)))
        for start in limits:
            row = deepcopy(self.row)
            change(row, 103, 7, start-182)
            if 0 <= start <= 364:
                host.validate(row, 0, A)
            else:
                with self.subTest(start=start), self.assertRaisesRegex(ValueError, 'PH103'):
                    host.validate(row, 0, A)

    def test_offset(self):
        """El desplazamiento absoluto importa incluso si se conserva cada intervalo."""
        for offset in (-1, 0, 2850, 2851, 4700):
            row = synthetic(offsets={i: offset for i in ALL})
            host.grid_period(row['ph'])
            if offset in (0, 2850):
                host.validate(row, 0, A)
            else:
                with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, 'offset'):
                    host.validate(row, 0, A)
        for i in (0, 7, 8, 9, 10, 103):
            row = synthetic(offsets={i: 2851})
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, f'PH{i} offset'):
                host.validate(row, 0, A)

    def test_lock_and_missing_grants(self):
        """Prueba indices con y sin asignacion al calibrar, repetir y comparar."""
        holes = {0, 8, 11, 103}
        row = synthetic(grants=set(ALL)-holes)
        for i in (0, 7, 8, 9, 10, 11, 103):
            before = deepcopy(row)
            flags = span_wire.decode(before['transport']['packets'][i].encode('ascii'))[2]
            self.assertTrue(flags & 8)
            host.validate(before, 0, A)
            change(before, i, 2, flags & ~8)
            host.validate(before, 0, A)
            self.assertEqual(host.geometry(before)[i].lock, 0)
            change(before, i, 7, 1)
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, 'sin referencia'):
                host.validate(before, 0, A)
            for start in (-1, 365):
                faulty = deepcopy(row)
                change(faulty, i, 7, start-host.geometry(faulty)[i].nominal)
                # CRC exterior y los dos enlaces de calibracion vuelven a ser validos.
                wire.admitted(faulty)
                with self.subTest(i=i, start=start), self.assertRaisesRegex(ValueError, f'PH{i} '):
                    host.validate(faulty, 0, A)

    def test_rebuilt_transport(self):
        """Una copia incoherente o un enlace antiguo no puede justificar la geometria."""
        for i in (0, 8, 10, 103):
            row = deepcopy(self.row)
            row['ph'][i]['cp'] = 1
            with self.assertRaisesRegex(ValueError, 'reconstruccion'):
                host.geometry(row)
            row = deepcopy(self.row)
            old.old.change(row, i, 7, -2)
            self.assertEqual(host.geometry(row)[i].cp, -2)
            with self.assertRaisesRegex(ValueError, 'enlace'):
                host.validate(row, 0, A)
            missing = deepcopy(row)
            missing['transport']['packets'].pop(i+104)
            missing['transport']['missing'][1].append(i)
            with self.assertRaisesRegex(ValueError, 'dos rondas'):
                host.geometry(missing)
            row['transport']['packets'][i] = self.row['transport']['packets'][i]
            with self.assertRaisesRegex(ValueError, 'distintas'):
                host.geometry(row)
        for key in ('offset', 'cp', 'lock', 'i'):
            row = deepcopy(self.row)
            row['ph'][0][key] = float(row['ph'][0][key])
            with self.assertRaises(ValueError):
                host.validate(row, 0, A)
        for group in ('ph', 'transport', 'grid'):
            with self.assertRaises(ValueError):
                host.geometry(self.row | {group: None})

    def test_chronology(self):
        """Conserva el veto por avance, cambios de periodo y desfase interior."""
        period = Fraction(479998239, 100)
        row = synthetic(period=period, offsets={i: 2750-i % 19 for i in ALL})
        host.validate(row, 0, A)
        low, high = host.grid_period(row['ph'])
        self.assertLess(low, period)
        self.assertLess(period, high)
        for i in (0, 6, 7, 8, 10, 103):
            faulty = deepcopy(self.row)
            change(faulty, i, 6, 2848)
            host.check_geometry(faulty)
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, 'rejilla'):
                host.validate(faulty, 0, A)
        for kwargs in (dict(times={1: 9599999, 2: 9600001}), dict(steps={8: 2}, times={8: 9600000}),
                       dict(times={12: 31200000}), dict(times={103: 28800002})):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                host.validate(synthetic(**kwargs), 0, A)
        for group, key in (('grid', 'mhz'), ('dual', 'total'), ('grid', 'skips'),
                           ('hyp', 'uncertain'), ('bank', 'bad'), ('si', 'si_errors')):
            row = deepcopy(self.row)
            row[group][key] += 1
            with self.subTest(group=group, key=key), self.assertRaises(ValueError):
                host.validate(row, 0, A)


def state():
    """Toma referencias y valores de cada punto de configuracion compartido."""
    return (twin_host.CONTROL, twin_host.SERIES, twin_host.OUTPUTS, twin_host.INVERSIONS,
            twin_host.IMAGE, twin_host.check_image, twin_host.validate, twin_host.configure,
            twin_metrics.CONTROL, twin_metrics.SERIES, twin_metrics.INVERSIONS, twin_metrics.history,
            twin_metrics.check_control, twin_metrics.report, twin_sessions.SERIES, fine_host.ORDER,
            fine_host.INVERSE, reusehold_host.INVERSE, hold_host.validate_join, phase_host.schedule,
            phase_host.session, phase_host.report)


class SeriesTests(unittest.TestCase):
    """Ejercita los diez turnos y toda la reserva historica sin archivos fisicos."""

    @classmethod
    def setUpClass(cls):
        cls.files = documents()

    def report(self, files, name):
        """Captura el resumen y el codigo de integridad de la auditoria."""
        with in_memory(files), redirect_stdout(StringIO()) as out:
            ok = metrics.report(name)
        self.output = out.getvalue()
        self.assertIn('18 archivos 72 prefijos de 96 y 22 barridos de 104', self.output)
        self.assertNotIn('70 prefijos', self.output)
        self.assertNotIn('20 barridos de 104', self.output)
        return ok

    def test_history(self):
        """Los dos controles TWIN cuentan incluso con un error declarado en el primero."""
        with in_memory(self.files):
            self.assertEqual({k: len(v) for k, v in metrics.history(CONTROL).items()}, {96: 72, 104: 22})
            with host.scope():
                self.assertEqual({k: len(v) for k, v in twin_metrics.history(A).items()}, {96: 72, 104: 22})
        for name in ('spancheck.json', 'gaincheck.json', 'twincheck.json'):
            files = self.files.copy()
            files.pop(name)
            with self.subTest(name=name), in_memory(files), self.assertRaises(FileNotFoundError):
                metrics.history(CONTROL)
        for i in range(2):
            for key in ('transport', 'twin'):
                files = deepcopy(self.files)
                row = files['twincheck.json']['sessions'][i]
                row[key]['packets'].pop()
                with self.subTest(i=i, key=key), in_memory(files), self.assertRaises(ValueError):
                    metrics.history(CONTROL)
        files = deepcopy(self.files)
        historical = files['twincheck.json']['sessions']
        historical.pop()
        with in_memory(files), self.assertRaisesRegex(ValueError, 'incompleto'):
            metrics.history(CONTROL)
        historical.append(historical[0] | dict(index=2, mode=3))
        with in_memory(files), self.assertRaises(ValueError):
            metrics.history(CONTROL)

    def test_archive_collisions(self):
        """El veto de la primera TWIN no permite reciclar su prefijo de 96."""
        for i in (0, 1):
            files = deepcopy(self.files)
            copied = deepcopy(files['twincheck.json']['sessions'][i])
            change(copied, 103, 7, 3)
            files[CONTROL]['sessions'][i] = copied
            with in_memory(files):
                self.assertEqual(metrics.read_series(CONTROL)[1], {i: 'barrido Y1 ya utilizado'})
                with self.assertRaisesRegex(ValueError, 'control tecnico MIDPOINT'):
                    metrics.prerequisites(A)
        for first, second, i, k in ((CONTROL, A, 0, 0), (CONTROL, B, 1, 3), (A, B, 2, 0),
                                    (A, A, 0, 2), (B, B, 1, 3)):
            files = deepcopy(self.files)
            original = files[first]['sessions'][i]
            current = deepcopy(original)
            current['index'] = k+1
            change(current, 103, 7, 1)
            files[second]['sessions'][k] = current
            if first == A and second == B:
                original['status'] = 'fallo'
                original['transport']['packets'] = original['transport']['packets'][104:200]
            with self.subTest(first=first, second=second), in_memory(files):
                self.assertEqual(metrics.read_series(second)[1], {k: 'barrido Y1 ya utilizado'})
                if second == B:
                    self.assertFalse(metrics.evaluate(B)[1])

    def test_schema_and_image(self):
        """Las huellas y los nombres deben pertenecer a cada archivo del protocolo."""
        for delta in ({'order': '3223'}, {'sessions': [None]*5}, {'sessions': {}}, {'extra': 1}):
            with in_memory(self.files | {A: self.files[A] | delta}), self.assertRaises(ValueError):
                metrics.read_series(A)
        with in_memory(self.files | {A: '{"order":"2323","order":"2323"}'}), \
                self.assertRaisesRegex(ValueError, 'duplicado'):
            metrics.read_series(A)
        for name in ('twincheck.json', CONTROL, A, B):
            files = self.files | {name: self.files[name] | {'sha256': '0'*64}}
            with self.subTest(name=name), in_memory(files), self.assertRaisesRegex(ValueError, 'SHA256'):
                metrics.evaluate(B)
        with in_memory(self.files), self.assertRaisesRegex(ValueError, 'desconocido'):
            metrics.read_series('twincheck.json')
        with self.assertRaisesRegex(ValueError, 'midpoint_b'):
            metrics.evaluate(A)
        with host.scope(), patch.object(Path, 'read_bytes', side_effect=(b'primera', b'segunda')):
            host.check_image(CONTROL, hashlib.sha256(b'primera').hexdigest())
            with host.scope(), self.assertRaisesRegex(ValueError, 'cambio de imagen'):
                host.check_image(A, hashlib.sha256(b'segunda').hexdigest())
        with patch.object(Path, 'read_bytes', return_value=b''), self.assertRaisesRegex(ValueError, 'vacia'):
            host.pin_image(CONTROL)

    def test_control_gate(self):
        """Un control sin aciertos puede pasar y uno con un solo margen negativo bloquea A y B."""
        files = deepcopy(self.files)
        files[CONTROL]['sessions'] = [synthetic(i, CONTROL, accepted=(), second=()) for i in range(2)]
        self.assertTrue(self.report(files, CONTROL))
        for line in ('Control tecnico MIDPOINT PASS', 'Integridad MIDPOINT PASS 2/2', 'Y1 416/416',
                     'T1 192/192', 'Total 11 0 10 0 01 0 00 160', 'Total admitido geometria PH 208/208',
                     'latencia de marca en ciclos', 'margen izquierdo', 'margen derecho', '96/286'):
            self.assertIn(line, self.output)
        self.assertTrue(self.report(files, A))
        self.assertTrue(self.report(files, B))
        row = files[CONTROL]['sessions'][0]
        change(row, 0, 7, 365-host.geometry(row)[0].nominal)
        self.assertFalse(self.report(files, CONTROL))
        for line in ('PH0 FFT fuera del banco', 'errores geometricos 1', 'Control tecnico MIDPOINT FAIL',
                     'Total observado geometria PH 208/208', 'Total admitido geometria PH 104/104'):
            self.assertIn(line, self.output)
        with in_memory(files):
            for name in SERIES:
                with self.assertRaisesRegex(ValueError, 'control tecnico MIDPOINT'):
                    metrics.prerequisites(name)

    def test_reports(self):
        """El informe compartido tambien usa el protocolo y denominadores MIDPOINT."""
        self.assertTrue(self.report(self.files, A))
        self.assertIn('B sigue previsto', self.output)
        self.assertTrue(self.report(self.files, B))
        for line in ('Integridad MIDPOINT PASS 8/8', 'Total comparables 640/640', 'identidades 128/128',
                     'Total admitido geometria PH 832/832', 'Y1 1664/1664', 'T1 768/768', 'SF6 832/832',
                     'PROBE 32/32', 'pares 384/384', '824/824', '67/640', 'Direccion inconsistente',
                     'modo 2', 'modo 3', 'fase 0', 'fase 6', 'orden UW', 'orden WU'):
            self.assertIn(line, self.output)
        with in_memory(self.files), host.scope(), redirect_stdout(StringIO()) as out:
            self.assertTrue(twin_metrics.report(B))
        self.assertEqual(self.output, out.getvalue())

    def test_vetoes(self):
        """Una geometria mala y un T1 fallido se informan aun con otros vetos."""
        files = deepcopy(self.files)
        rows = files[A]['sessions']
        rows[0] = synthetic(0, A, times={8: 28800002})
        change(rows[0], 10, 7, 365-host.geometry(rows[0])[10].nominal)
        edit(rows[0], 1, 65, bytes([0xa3]))
        rows[0]['twin']['err'] = 1
        rows[1] = {}
        rows[2] = synthetic(2, A, grants=set(ALL)-{11})
        rows.pop()
        self.assertFalse(self.report(files, A))
        self.assertFalse(self.report(files, B))
        for line in ('PH10 FFT fuera del banco', 'veto independiente de calendario',
                     'errores declarados T1END 1', 'sesion 4 modo 3 inv 1 FAIL sin iniciar',
                     'Integridad MIDPOINT FAIL 5/8', 'Direccion y magnitud sin evaluar',
                     'Total comparables 399/640', 'ausente 1 tecnico 1 veto 0 excluida 79 sin_verificar 160',
                     'Total observado geometria PH 624/832 sin verificar 208',
                     'Total admitido geometria PH 520/520', 'Total fuera de admision geometria PH 104/312'):
            self.assertIn(line, self.output)
        self.assertNotIn('Magnitud absoluta', self.output)
        with in_memory(files):
            self.assertEqual(metrics.read_series(B)[1], {})
            files.pop(A)
            with self.assertRaises(FileNotFoundError):
                metrics.prerequisites(B)


    def test_scopes(self):
        """El contexto es anidable y cada error restaura los lectores compartidos."""
        original = state()
        self.assertEqual(twin_host.CONTROL, 'twincheck.json')
        for name in PLAN:
            with host.configure(name):
                self.assertEqual((twin_host.CONTROL, twin_metrics.CONTROL), (CONTROL, CONTROL))
                self.assertEqual((twin_host.SERIES, twin_metrics.SERIES, twin_sessions.SERIES), (SERIES,)*3)
                self.assertEqual((twin_host.INVERSIONS, twin_metrics.INVERSIONS), (PLAN, PLAN))
                self.assertEqual((fine_host.ORDER, fine_host.INVERSE, reusehold_host.INVERSE),
                                 (host.OUTPUTS[name], PLAN[name], PLAN[name]))
                self.assertIs(hold_host.validate_join, host.validate_join)
                current = state()
                for i, row in enumerate(self.files[name]['sessions']):
                    before = deepcopy(row)
                    with host.scope():
                        counts = twin_host.validate(row, i, name)
                        self.assertEqual(counts, Counter(Y1=208, T1=96, PROBE=4, SF5=104, SF6=104,
                                                         pares=48, completas=96, ausentes=0,
                                                         identidades=16, comparaciones=80))
                        self.assertEqual(row, before)
                    self.assertEqual(state(), current)
                with self.assertRaisesRegex(RuntimeError, 'interrupcion'):
                    with host.configure(B):
                        raise RuntimeError('interrupcion')
                self.assertEqual(state(), current)
                invalid = deepcopy(self.files[name]['sessions'][0])
                invalid['probe'][0]['alt'] = 250000
                with self.assertRaisesRegex(ValueError, 'PROBE'):
                    host.validate(invalid, 0, name)
                self.assertEqual(state(), current)
            self.assertEqual(state(), original)
        with self.assertRaises(ValueError), host.configure('twincheck.json'):
            self.fail('se admitio un nombre anterior')
        self.assertEqual(state(), original)
        with self.assertRaises(RuntimeError), host.scope():
            with host.scope():
                raise RuntimeError('interrupcion')
        self.assertEqual(state(), original)
        self.assertIs(twin_host.validate, midpoint_scope.twin_validate)
        self.assertIs(twin_metrics.history, midpoint_scope.twin_history)
        self.assertIs(hold_host.validate_join, twin_host.original_join)

    def test_entry(self):
        """Simula FOLLOW hasta el puerto en memoria y comprueba las salidas exclusivas."""
        original = state()
        streams = {name: [b'\r\n'.join(records(i, name))+b'\r\n' for i in range(len(inv))]
                   for name, inv in PLAN.items()}

        def simulate(port, image, name, order):
            self.assertEqual(order, host.OUTPUTS[name])
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE, reusehold_host.INVERSE),
                             (order, PLAN[name], PLAN[name]))
            self.assertEqual(phase_host.schedule(3), [1]*104)
            self.assertIs(phase_host.report, host.report)
            for i, mode in enumerate(order):
                row = dict(index=i+1, mode=int(mode), status='started', trace=[], ph=[])
                with base.SyntheticStream(streams[name][i]) as stream, patch.object(phase_host, 'time', old.clock()):
                    phase_host.session(stream, row, base.cd)
                    self.assertEqual(row, self.files[name]['sessions'][i])
                    self.assertEqual((fine_host.ORDER, fine_host.INVERSE), (order, PLAN[name]))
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
            for image, name in (('twin.bin', CONTROL), ('otra/midpoint.bin', CONTROL), (host.IMAGE, 'otro.json')):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, name])
            files.pop(B)
            files[CONTROL] = self.files[CONTROL] | {'sha256': '0'*64}
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['OFFLINE', host.IMAGE, B])
            files[CONTROL] = self.files[CONTROL]
            files[A] = self.files[A] | {'sha256': '0'*64}
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['OFFLINE', host.IMAGE, B])
            self.assertEqual(run.call_count, 3)
            files[A] = self.files[A]
            run.side_effect = RuntimeError('interrupcion simulada')
            with self.assertRaisesRegex(RuntimeError, 'interrupcion'):
                host.main(['OFFLINE', host.IMAGE, B])
            self.assertEqual(state(), original)

    def test_direction_and_magnitude(self):
        """Mantiene el limite de cinco sesiones y los dos lados de 67 sobre 640."""
        samples = []
        for name in SERIES:
            for i, row in enumerate(self.files[name]['sessions']):
                samples.append(metrics.positions(name, i, row, None))
        for deltas, sign, magnitude in (((14, 13, 13, 0, 13, 13, 0, 0), 1, False),
                                        ((15, 13, 13, 0, 13, 13, 0, 0), 1, True),
                                        ((17, 17, 0, 0, 17, 16, 0, 0), 0, True),
                                        ((16, 16, 16, 16, 3, 0, 0, 0), 0, True),
                                        ((0,)*8, 0, False)):
            for factor in (-1, 1):
                rows = []
                for group, delta in zip(samples, deltas, strict=True):
                    for item in group:
                        if not item.identity:
                            status = ('01' if factor > 0 else '10') if delta else '00'
                            item = item._replace(status=status)
                            delta = max(0, delta-1)
                        rows.append(item)
                direction, mag, balances = metrics.direction(rows)
                self.assertEqual((direction, mag), (factor*sign, magnitude))
                self.assertEqual(balances['reinicios'], tuple(factor*d for d in deltas))
        with self.assertRaisesRegex(ValueError, 'cobertura'):
            metrics.direction(rows[1:])

    def test_empty_suite(self):
        """Una bateria vacia nunca es una verificacion correcta."""
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                metrics.self_test()


if __name__ == '__main__':
    unittest.main()
