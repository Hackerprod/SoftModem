# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ensayos PACED con entradas sinteticas, huellas de prueba y salida solo en memoria."""
from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
from fractions import Fraction
from functools import cache
import hashlib
from io import StringIO
import json
from pathlib import Path
from types import ModuleType
import unittest
from unittest.mock import patch

import fine_host
import midpoint_metrics
import midpoint_scope
import paced_host as host
from paced_host import CONTROL, SERIES
import paced_metrics as metrics
import paced_scope
import phase_host
import twin_host
import twin_metrics
import twin_wire as wire

# Los generadores heredados solo necesitan el lector de lineas y nunca instancian un puerto.
with patch.dict('sys.modules', serial=ModuleType('serial')):
    from angle_reader_test import BINARY
    import midpoint_reader_test as previous
    import twin_reader_test as old
    from twin_reader_test import ALL, DIGEST, change, edit

A, B = SERIES
PLAN = {CONTROL: '00', A: '0011', B: '1100'}
BASE = dict(zip(PLAN, old.PLAN, strict=True))
OLD_IMAGE = b'imagen sintetica MIDPOINT'


def records(index=0, name=A, **kwargs):
    """Distingue cada barrido sintetico por su marca, independientemente de los aciertos."""
    kwargs.setdefault('salt', 2500 + 10*list(PLAN).index(name))
    return old.records(index, BASE[name], **kwargs)


def replay(lines, index=0, name=A):
    """Usa el flujo fragmentado de TWIN en memoria dentro del calendario de PACED."""
    with host.scope(), patch.object(old, 'PLAN', PLAN):
        return old.replay(lines, index, name)


def synthetic(index=0, name=A, **kwargs):
    """Genera ambas rondas y entrega las lineas al lector compartido."""
    return replay(records(index, name, **kwargs), index, name)


def _encode(value):
    """Preserva las entradas binarias y los documentos con claves duplicadas."""
    if isinstance(value, bytes):
        return value
    return (value if isinstance(value, str) else json.dumps(value)).encode('utf8')


@cache
def _historic_bytes():
    """Fija una unica referencia inmutable para verificar alteraciones posteriores del banco."""
    rows = [previous.synthetic(i, previous.CONTROL) for i in range(2)]
    lost = rows[1]['transport']
    del lost['packets'][1:3]
    lost.update(missing=[[1, 2], []], damaged=1)
    rows[1]['status'] = 'rondas Y1 incompletas'
    return _encode(dict(order='23', sha256=hashlib.sha256(OLD_IMAGE).hexdigest(), sessions=rows))


def documents():
    """Reserva los dos antecedentes incompletos y crea las diez sesiones del nuevo plan."""
    files = previous.documents()
    for name in previous.SERIES:
        files.pop(name)
    files[midpoint_scope.CONTROL] = json.loads(_historic_bytes())
    files[midpoint_scope.IMAGE] = OLD_IMAGE
    files[midpoint_scope.TWIN_IMAGE] = files[host.IMAGE] = BINARY
    for name, inv in PLAN.items():
        rows = [synthetic(i, name) for i in range(len(inv))]
        files[name] = dict(order='23'*(len(inv)//2), sha256=DIGEST, sessions=rows)
    return files


@contextmanager
def in_memory(files):
    """Sustituye solo durante la prueba el sistema de archivos y las dos huellas historicas."""
    def read(path):
        if path.name not in files:
            raise FileNotFoundError(path.name)
        return _encode(files[path.name])

    with patch.object(paced_scope, 'MIDPOINT_JSON', hashlib.sha256(_historic_bytes()).hexdigest()), \
            patch.object(paced_scope, 'MIDPOINT_BIN', hashlib.sha256(OLD_IMAGE).hexdigest()), \
            patch.object(Path, 'read_bytes', read), \
            patch.object(Path, 'read_text', lambda path, encoding: read(path).decode(encoding)), \
            patch.object(Path, 'exists', lambda path: path.name in files):
        yield


def state():
    """Captura las referencias compartidas para detectar fugas aun si hubo una excepcion."""
    return previous.state() + (midpoint_metrics.host, midpoint_metrics.CONTROL, midpoint_metrics.SERIES,
                               midpoint_metrics.INVERSIONS, midpoint_metrics.evaluate, midpoint_metrics.read_series,
                               getattr(midpoint_metrics, 'print', None), wire.packets, wire.unpack,
                               midpoint_scope._images, paced_scope._images)


class ReaderTests(unittest.TestCase):
    """Mantiene un juego de documentos inmutable y altera solo copias locales de cada sesion."""

    @classmethod
    def setUpClass(cls):
        cls.files = documents()

    def audit(self, name, expected, files=None):
        """Comprueba la integridad y la restauracion de etiquetas en cada salida."""
        before = state()
        with in_memory(self.files if files is None else files), redirect_stdout(StringIO()) as out:
            self.assertIs(metrics.report(name), expected)
        self.assertEqual(state(), before)
        text = out.getvalue()
        self.assertIn('19 archivos 74 prefijos de 96 y 24 barridos de 104', text)
        self.assertNotIn('Integridad MIDPOINT', text)
        self.assertNotIn('18 archivos', text)
        return text

    def test_history(self):
        """Ambos antecedentes se reservan aun cuando faltan dos copias en el segundo."""
        with in_memory(self.files):
            self.assertEqual({k: len(v) for k, v in metrics.history(CONTROL).items()}, {96: 74, 104: 24})
            with host.scope():
                self.assertIs(twin_metrics.history, host.history)
                self.assertEqual({k: len(v) for k, v in twin_metrics.history(B).items()}, host.HISTORY)
        first, lost = self.files[midpoint_scope.CONTROL]['sessions']
        self.assertEqual(len(wire.packets(first)), 48)
        self.assertEqual(paced_scope._partial_links(lost), 44)
        with self.assertRaisesRegex(ValueError, 'rondas Y1'):
            wire.packets(lost, diagnostic=True)
        with self.assertRaisesRegex(ValueError, 'rondas Y1'):
            host.validate(lost | dict(status='complete'), 1, CONTROL)

    def test_fixed_hashes(self):
        """Un cambio de bytes, incluso sin cambiar valores JSON, invalida la reserva."""
        for name in ('spancheck.json', 'gaincheck.json', 'twincheck.json',
                     midpoint_scope.CONTROL, midpoint_scope.IMAGE):
            files = self.files.copy()
            files.pop(name)
            with self.subTest(name=name), in_memory(files), self.assertRaises(FileNotFoundError):
                metrics.history(A)
        for name in (midpoint_scope.CONTROL, midpoint_scope.IMAGE):
            files = self.files | {name: _encode(self.files[name])+b' '}
            with self.subTest(name=name), in_memory(files), self.assertRaisesRegex(ValueError, 'SHA256'):
                metrics.history(CONTROL)

    def test_pattern(self):
        """Verifica por separado los huecos, el cierre, ambas copias y los enlaces disponibles."""
        def check(data):
            paced_scope._reserve_midpoint({96: set(), 104: set()}, data)

        original = self.files[midpoint_scope.CONTROL]
        with in_memory(self.files):
            check(original)
            for delta in (dict(sessions=original['sessions'][:1]), dict(order='32'), dict(sha256=DIGEST)):
                with self.assertRaises(ValueError):
                    check(original | delta)
            for index in (0, 1):
                for group, key in (('transport', 'damaged'), ('transport', 'err'),
                                   ('twin', 'err'), ('twin', 'count')):
                    data = deepcopy(original)
                    data['sessions'][index][group][key] += 1
                    with self.subTest(index=index, group=group, key=key), self.assertRaises(ValueError):
                        check(data)
            for j in (0, 1, 6, 47):
                data = deepcopy(original)
                old.flip(data['sessions'][1], j, 4, 1)
                with self.subTest(j=j), self.assertRaisesRegex(ValueError, 'enlace'):
                    check(data)
            data = deepcopy(original)
            edit(data['sessions'][1], 2, 4, b'bad!', turns=(1,))
            with self.assertRaisesRegex(ValueError, 'copias'):
                check(data)
            data = deepcopy(original)
            other = previous.synthetic(1, previous.CONTROL)
            other['status'] = data['sessions'][1]['status']
            del other['transport']['packets'][2:4]
            other['transport'].update(missing=[[2, 3], []], damaged=1)
            data['sessions'][1] = other
            with self.assertRaisesRegex(ValueError, 'patron'):
                check(data)

    def test_reserved_prefixes(self):
        """Cambiar solo PH103 no permite reciclar el prefijo de un control vetado."""
        for i in (0, 1):
            copied = previous.synthetic(i, previous.CONTROL)
            change(copied, 103, 7, 1)
            host.validate(copied, i, CONTROL)
            data = deepcopy(self.files[CONTROL])
            data['sessions'][i] = copied
            with self.subTest(i=i), in_memory(self.files | {CONTROL: data}):
                self.assertEqual(metrics.read_series(CONTROL)[1], {i: 'barrido Y1 ya utilizado'})
                for name in SERIES:
                    with self.assertRaisesRegex(ValueError, 'control tecnico PACED'):
                        metrics.prerequisites(name)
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
            with self.subTest(first=first, second=second), in_memory(files):
                self.assertEqual(metrics.read_series(second)[1], {j: 'barrido Y1 ya utilizado'})
                self.assertFalse(metrics.evaluate(B)[1])

    def test_transport(self):
        """El lector real recibe duplicados, desorden, dano y la perdida exacta de MIDPOINT."""
        lines = records()
        t = lines.index(old.END) - 96
        y = lines.index(old.END) + 1
        for start in (t, t+48, y, y+104):
            for action in ('falta', 'duplicado', 'orden', 'dano'):
                broken = lines.copy()
                if action == 'falta':
                    broken.pop(start)
                elif action == 'duplicado':
                    broken.insert(start, lines[start])
                elif action == 'orden':
                    broken[start:start+2] = reversed(broken[start:start+2])
                else:
                    broken[start] = broken[start][:-1]+b'!'
                with self.subTest(start=start, action=action), self.assertRaises(ValueError):
                    host.validate(replay(broken), 0, A)
        row = replay([*lines[:y+1], b'Y1 danada', *lines[y+3:]])
        self.assertEqual(row['transport']['missing'], [[1, 2], []])
        self.assertEqual(row['transport']['damaged'], 1)
        with self.assertRaisesRegex(ValueError, 'rondas Y1'):
            host.validate(row, 0, A)
        for j in (0, 2, 3, 4, 5, 47):
            row = deepcopy(self.files[A]['sessions'][0])
            old.flip(row, j, 4, 1)
            with self.subTest(j=j), self.assertRaisesRegex(ValueError, 'enlace'):
                host.validate(row, 0, A)

    def test_geometry(self):
        """Las pausas del informe no desplazan la ventana ni una sola posicion."""
        self.assertEqual(host.advance(), 2850)
        for offset in (-1, 0, 2850, 2851):
            row = synthetic(offsets=dict.fromkeys(ALL, offset))
            host.grid_period(row['ph'])
            if 0 <= offset <= 2850:
                host.validate(row, 0, A)
            else:
                with self.assertRaisesRegex(ValueError, 'offset'):
                    host.validate(row, 0, A)
        base = synthetic(offsets=dict.fromkeys(ALL, 2850), grants=set(ALL)-{103})
        for i in (0, 8, 10, 103):
            for start in (-80, -1, 0, 182, 361, 364, 365, 366):
                row = deepcopy(base)
                change(row, i, 7, start-182)
                wire.admitted(row)
                w = host.geometry(row)[i]
                self.assertEqual(w.left, Fraction(start*25, 24).__floor__())
                self.assertEqual(w.last, Fraction((start+15359)*25, 24).__ceil__())
                if 0 <= start <= 364:
                    host.validate(row, 0, A)
                else:
                    with self.subTest(i=i, start=start), self.assertRaisesRegex(ValueError, f'PH{i} '):
                        host.validate(row, 0, A)

    def test_chronology(self):
        """Contrasta las cotas de todos los intervalos y una deriva con enlaces recalculados."""
        period = Fraction(479998239, 100)
        row = synthetic(period=period, offsets={i: 2750-i % 19 for i in ALL})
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
            faulty = deepcopy(row)
            change(faulty, i, 6, row['ph'][i]['offset']+2)
            wire.admitted(faulty)
            host.check_geometry(faulty)
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, 'rejilla'):
                host.validate(faulty, 0, A)
        for kwargs in (dict(times={1: 9599999, 2: 9600001}), dict(steps={8: 2}, times={8: 9600000}),
                       dict(times={12: 31200000}), dict(times={103: 28800002})):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                host.validate(synthetic(**kwargs), 0, A)

    def test_images_and_schema(self):
        """Una imagen vacia, cambiada o antigua no habilita una serie nueva."""
        for name in (CONTROL, A, B):
            files = self.files | {name: self.files[name] | dict(sha256='0'*64)}
            with self.subTest(name=name), in_memory(files), self.assertRaisesRegex(ValueError, 'SHA256'):
                metrics.evaluate(B)
        for image in (b'', OLD_IMAGE):
            with in_memory(self.files | {host.IMAGE: image}), self.assertRaises(ValueError):
                host.pin_image(CONTROL)
        with host.scope(), patch.object(Path, 'read_bytes', side_effect=(b'primera', b'segunda')):
            host.check_image(CONTROL, hashlib.sha256(b'primera').hexdigest())
            with host.scope(), self.assertRaisesRegex(ValueError, 'cambio de imagen'):
                host.check_image(A, hashlib.sha256(b'segunda').hexdigest())
        for value in (dict(order='3223'), dict(sessions=[None]*5), dict(sessions={}), dict(extra=1)):
            with in_memory(self.files | {A: self.files[A] | value}), self.assertRaises(ValueError):
                metrics.read_series(A)
        with in_memory(self.files | {A: '{"order":"2323","order":"2323"}'}), \
                self.assertRaisesRegex(ValueError, 'duplicado'):
            metrics.read_series(A)
        with self.assertRaisesRegex(ValueError, 'paced_b'):
            metrics.evaluate(A)

    def test_control(self):
        """Dos controles sin aciertos pueden pasar. Una sola copia perdida bloquea A y B."""
        data = deepcopy(self.files[CONTROL])
        data['sessions'] = [synthetic(i, CONTROL, accepted=(), second=()) for i in range(2)]
        files = self.files | {CONTROL: data}
        text = self.audit(CONTROL, True, files)
        for key in ('Control tecnico PACED PASS', 'Integridad PACED PASS 2/2', 'Y1 416/416', 'T1 192/192',
                    'Total 11 0 10 0 01 0 00 160', 'Total admitido geometria PH 208/208', '96/286'):
            self.assertIn(key, text)
        self.assertNotIn('Magnitud absoluta', text)
        row = data['sessions'][1]
        del row['transport']['packets'][1:3]
        row['transport'].update(missing=[[1, 2], []], damaged=1)
        text = self.audit(CONTROL, False, files)
        for key in ('Integridad PACED FAIL 1/2', 'Control tecnico PACED FAIL', 'T1 96/192', 'Y1 208/416'):
            self.assertIn(key, text)
        with in_memory(files), patch.object(phase_host, 'run') as run:
            for name in SERIES:
                files.pop(name)
                with self.assertRaisesRegex(ValueError, 'control tecnico PACED'):
                    host.main(['OFFLINE', host.IMAGE, name])
            run.assert_not_called()

    def test_complete(self):
        """Las posiciones de control no cuentan entre las 640 comparaciones principales."""
        self.assertIn('B sigue previsto', self.audit(A, True))
        text = self.audit(B, True)
        for key in ('Integridad PACED PASS 8/8', 'Total comparables 640/640', 'identidades 128/128',
                    'Total admitido geometria PH 832/832', 'Y1 1664/1664', 'T1 768/768', 'SF6 832/832',
                    'PROBE 32/32', 'pares 384/384', '824/824', '67/640', 'Direccion inconsistente',
                    'modo 2', 'modo 3', 'fase 0', 'fase 6', 'orden UW', 'orden WU', '9600000'):
            self.assertIn(key, text)
        with host.scope(), in_memory(self.files), redirect_stdout(StringIO()) as out:
            self.assertTrue(twin_metrics.report(B))
        self.assertEqual(text, out.getvalue())

    def test_exclusions(self):
        """Un fallo o un turno sin iniciar en A permite B pero impide el dictamen de repeticion."""
        block = deepcopy(self.files[A])
        rows = block['sessions']
        change(rows[0], 10, 7, 365-host.geometry(rows[0])[10].nominal)
        rows[1] = {}
        rows[2] = synthetic(2, A, grants=set(ALL)-{11})
        rows.pop()
        files = self.files | {A: block}
        text = self.audit(B, False, files)
        for key in ('PH10 FFT fuera del banco', 'sesion 4 modo 3 inv 1 FAIL sin iniciar',
                    'Integridad PACED FAIL 5/8', 'Direccion y magnitud sin evaluar',
                    'Total comparables 399/640', 'Total observado geometria PH 624/832 sin verificar 208',
                    'Total admitido geometria PH 520/520', 'Total fuera de admision geometria PH 104/312'):
            self.assertIn(key, text)
        self.assertNotIn('Magnitud absoluta', text)
        with in_memory(files), patch.object(phase_host, 'run', return_value=0) as run:
            self.assertEqual(metrics.read_series(B)[1], {})
            files.pop(B)
            self.assertEqual(host.main(['OFFLINE', host.IMAGE, B]), 0)
            run.assert_called_once_with('OFFLINE', host.IMAGE, B, '2323')
            files.pop(A)
            with self.assertRaises(FileNotFoundError):
                host.main(['OFFLINE', host.IMAGE, B])

    def test_entry(self):
        """Simula el puerto con lineas fragmentadas y verifica la creacion exclusiva antes de FOLLOW."""
        original = state()
        files = self.files.copy()
        # El generador usa su propio lector. Preparar los bytes antes de configurar FOLLOW.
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

        with in_memory(files), patch.object(phase_host, 'run', side_effect=measure) as run:
            for name in PLAN:
                args = ['OFFLINE', host.IMAGE, name]
                with self.assertRaisesRegex(ValueError, 'sustituir'):
                    host.main(args)
                saved = files.pop(name)
                self.assertEqual(host.main(args), 0)
                files[name] = saved
                self.assertEqual(state(), original)
            for image, name in ((midpoint_scope.IMAGE, CONTROL), ('otra/paced.bin', CONTROL),
                                (host.IMAGE, midpoint_scope.CONTROL)):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, name])
            self.assertEqual(run.call_count, 3)
            run.side_effect = RuntimeError('interrupcion simulada')
            files.pop(B)
            with self.assertRaisesRegex(RuntimeError, 'interrupcion'):
                host.main(['OFFLINE', host.IMAGE, B])
        self.assertEqual(state(), original)

    def test_context(self):
        """Una excepcion anidada restaura PACED, MIDPOINT y el lector original."""
        original = state()
        with midpoint_scope.scope():
            outer = state()
            with host.configure(B):
                self.assertEqual((twin_host.CONTROL, twin_metrics.CONTROL), (CONTROL, CONTROL))
                self.assertEqual((twin_host.SERIES, twin_metrics.SERIES), (SERIES, SERIES))
                self.assertEqual((twin_host.INVERSIONS, twin_metrics.INVERSIONS), (PLAN, PLAN))
                inner = state()
                with self.assertRaisesRegex(RuntimeError, 'interrupcion'), host.configure(CONTROL):
                    raise RuntimeError('interrupcion')
                self.assertEqual(state(), inner)
                with in_memory(self.files), patch.object(midpoint_metrics, 'report', side_effect=RuntimeError):
                    with self.assertRaises(RuntimeError):
                        metrics.report(B)
                self.assertEqual(state(), inner)
            self.assertEqual(state(), outer)
        self.assertEqual(state(), original)
        with self.assertRaises(ValueError), host.configure(midpoint_scope.CONTROL):
            self.fail('se admitio un archivo MIDPOINT')
        self.assertEqual(state(), original)

    def test_thresholds(self):
        """Ejercita ambos signos a cada lado del minimo de cinco y del umbral de magnitud."""
        groups = [metrics.positions(name, i, row, None) for name in SERIES
                  for i, row in enumerate(self.files[name]['sessions'])]
        for deltas, sign, magnitude in (((14, 13, 13, 0, 13, 13, 0, 0), 1, False),
                                        ((15, 13, 13, 0, 13, 13, 0, 0), 1, True),
                                        ((17, 17, 0, 0, 17, 16, 0, 0), 0, True),
                                        ((16, 16, 16, 16, 3, 0, 0, 0), 0, True)):
            for factor, decision in ((-1, '10'), (1, '01')):
                rows = []
                for group, delta in zip(groups, deltas, strict=True):
                    for p in group:
                        if not p.identity:
                            p = p._replace(status=decision if delta else '00')
                            delta = max(0, delta-1)
                        rows.append(p)
                self.assertEqual(metrics.direction(rows)[:2], (factor*sign, magnitude))
        with self.assertRaisesRegex(ValueError, 'cobertura'):
            metrics.direction(rows[:-1])

    def test_empty_suite(self):
        """Un banco vacio nunca certifica el lector."""
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                metrics.self_test()


if __name__ == '__main__':
    unittest.main()
