# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba BUOY con dos arranques historicos y diez intentos sinteticos en memoria."""
from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

import buoy_host as host
import buoy_scope as gate
import fine_host
import focal_reader_test as bank
import phase_host
import sign_wire

CONTROL, A, B = 'buoycheck.json', 'buoy_a.json', 'buoy_b.json'
PLAN = {CONTROL: '00', A: '0011', B: '1100'}
BASE = dict(zip(PLAN, bank.PLAN, strict=True))
BINARY = b'imagen sintetica BUOY'
DIGEST = hashlib.sha256(BINARY).hexdigest()
MEMORY = dict(stack_min=1500, heap_init=9000, largest_init=1300)
encode = bank.tide.coast.previous._encode


def with_memory(row):
    """El banco previo no necesitaba medir pila ni heap y los inicializaba en cero."""
    return row | dict(mib=row['mib'] | MEMORY)


def boot(i):
    """No hay READY ni orden de captura tras el error de inicializacion."""
    return bank.replay(b'CHECK ok=1\nERR init=-42\n', i, bank.CONTROL, catch=True)


def documents():
    """Reutiliza solo paquetes sinteticos y deja separados los fallos de la imagen anterior."""
    files = bank.documents()
    for name, previous in BASE.items():
        data = files.pop(previous)
        files[name] = dict(order=data['order'], sha256=DIGEST,
                           sessions=[with_memory(r) for r in data['sessions']])
    files[bank.CONTROL] = dict(order='23', sha256=bank.DIGEST, sessions=[boot(i) for i in range(2)])
    files[host.IMAGE] = BINARY
    return files


def historical_hashes(files):
    """Fija las huellas del banco antes de alterar una copia."""
    return bank.historical_hashes(files), hashlib.sha256(encode(files[bank.CONTROL])).hexdigest()


@contextmanager
def in_memory(files, hashes):
    """El acceso a archivos y los sellos de prueba se restauran tambien en caso de veto."""
    prior, control = hashes
    with bank.in_memory(files, prior), patch.object(gate, 'FOCAL_BIN', bank.DIGEST), \
            patch.object(gate, 'FOCAL_JSON', control):
        yield


def fragments(i, name):
    """Completa los contadores de MIB en el flujo de prueba que recibira el lector real."""
    lines = bank.records(i, BASE[name])
    for j, line in enumerate(lines):
        if line.startswith(b'MIB '):
            fields = line.decode('ascii').split()
            for k, v in MEMORY.items():
                fields[fields.index(k+'=0')] = f'{k}={v}'
            lines[j] = ' '.join(fields).encode('ascii')
    return b'\r\n'.join(lines)+b'\r\n'


class ReaderTests(unittest.TestCase):
    """Comprueba el acceso al plan y la restauracion de los lectores tras fallos."""

    @classmethod
    def setUpClass(cls):
        cls.files = documents()
        cls.hashes = historical_hashes(cls.files)

    def test_history(self):
        """Las dos salidas anteriores no suman prefijos y un solo byte cambiado las invalida."""
        with in_memory(self.files, self.hashes):
            seen = host.history(CONTROL)
            self.assertEqual({k: len(v) for k, v in seen.items()}, {96: 95, 104: 45})
            self.assertEqual(host.pin_image(CONTROL), DIGEST)
        for key in (bank.host.IMAGE, bank.CONTROL, *bank.tide.PLAN):
            files = self.files | {key: encode(self.files[key])+b' '}
            with self.subTest(key=key), in_memory(files, self.hashes), self.assertRaisesRegex(ValueError, 'SHA256'):
                host.history(CONTROL)

    def test_history_structure(self):
        """Aun con huella coincidente el control anterior exige ambos errores sin paquetes."""
        data = self.files[bank.CONTROL]
        a, b = data['sessions']
        invalid = dict.fromkeys(range(2), 'reinicio incompleto')
        for changes in (dict(status='complete'), dict(status='ERR init=-41'), dict(index=True),
                        dict(mode=3), dict(inv=1), dict(plan=2), dict(check=False), dict(probe=[{}]),
                        dict(ph=[{}]), dict(coast={}), dict(transport={}), dict(focal=dict(packets=['X']))):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                gate._check_prior(data | dict(sessions=[a | changes, b]), invalid)
        for rows in ([b, a], [a], [a, a], []):
            with self.assertRaises(ValueError):
                gate._check_prior(data | dict(sessions=rows), invalid)

    def test_memory(self):
        """Exige marcas positivas coherentes y conserva los vetos de bancos y de asignacion."""
        row = self.files[CONTROL]['sessions'][0]
        self.assertEqual(gate.memory(row), (1500, 1000, 9000, 1300))
        for group, field in (('mib', 'stack_min'), ('dual', 'stack'), ('mib', 'heap_init'),
                             ('mib', 'largest_init')):
            for bad in (0, -1, 2**32, False, 1.0, None):
                changed = row | {group: row[group] | {field: bad}}
                with self.subTest(group=group, field=field, bad=bad), self.assertRaises(ValueError):
                    host.validate(changed, 0, CONTROL)
            missing = row | {group: {k: v for k, v in row[group].items() if k != field}}
            with self.assertRaises(ValueError):
                host.validate(missing, 0, CONTROL)
        for group, field, value in (('mib', 'largest_init', 9001), ('mib', 'alloc_error', 1),
                                    ('bank', 'err', 1), ('pool', 'err', 1), ('pool', 'freed', 2),
                                    ('focal', 'err', 1), ('coast', 'err', 1), ('transport', 'err', 1)):
            with self.subTest(group=group, field=field), self.assertRaises(ValueError):
                host.validate(row | {group: row[group] | {field: value}}, 0, CONTROL)
        valid = row | dict(mib=row['mib'] | dict(stack_min=1, heap_init=1, largest_init=1),
                           dual=row['dual'] | dict(stack=1))
        self.assertEqual(host.validate(valid, 0, CONTROL)['F1'], 32)

    def test_unchanged_focal_reader(self):
        """Todos los modos pasan por las mismas comprobaciones de las dos rondas."""
        self.assertIs(host.FocalRecords, bank.host.FocalRecords)
        self.assertEqual(host.OUTPUTS, {CONTROL: '23', A: '2323', B: '2323'})
        self.assertEqual(host.INVERSIONS, PLAN)
        for name, base in BASE.items():
            for i, row in enumerate(self.files[name]['sessions']):
                with self.subTest(name=name, i=i):
                    before = deepcopy(row)
                    counts = host.validate(row, i, name)
                    self.assertEqual(counts, bank.host.validate(row, i, base))
                    self.assertEqual([counts[k] for k in ('PROBE', 'Y1', 'C1', 'F1')], [4, 208, 96, 32])
                    self.assertEqual(before, row)

    def test_control_blocks_both_series(self):
        """La validacion de ambos controles es anterior al acceso al lector."""
        data = self.files[CONTROL]
        first, second = data['sessions']
        for bad in (boot(1), second | dict(mib=second['mib'] | dict(stack_min=0)),
                    second | dict(focal=dict(packets=[], count=0, err=1))):
            files = self.files | {CONTROL: data | dict(sessions=[first, bad])}
            files.pop(B)
            with in_memory(files, self.hashes), patch.object(phase_host, 'run') as run:
                for name in (B, A):
                    files.pop(name, None)
                    with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'control tecnico BUOY'):
                        host.main(['OFFLINE', host.IMAGE, name])
                run.assert_not_called()

    def test_prefix_reservations(self):
        """Un veto en A sigue reservando sus 96 primeras posiciones frente al bloque B."""
        files = self.files | {k: deepcopy(self.files[k]) for k in (A, B)}
        prior = files[A]['sessions'][2]
        prior['mib']['heap_init'] = 0
        offsets = {p['i']: p['offset'] for p in prior['ph']}
        copy = with_memory(bank.synthetic(0, bank.B, offsets=offsets, locks={103: 1}))
        self.assertEqual(prior['transport']['packets'][:96], copy['transport']['packets'][:96])
        self.assertNotEqual(prior['transport']['packets'][103], copy['transport']['packets'][103])
        files[B]['sessions'][0] = copy
        with in_memory(files, self.hashes):
            blocks, ok = gate.evaluate(B)
            self.assertFalse(ok)
            self.assertEqual(blocks[0][1], {2: 'heap BUOY invalido'})
            self.assertEqual(blocks[1][1], {0: 'barrido Y1 ya utilizado'})
            self.assertEqual(host.read_series(B)[1], blocks[1][1])
            with redirect_stdout(StringIO()):
                self.assertEqual(host.report(B), 2)

    def test_image_and_document(self):
        """Ninguna imagen anterior ni un archivo de otra serie pueden habilitar BUOY."""
        for wrong in (b'', bank.BINARY, bank.tide.coast.BINARY, bank.tide.coast.previous.BINARY):
            with in_memory(self.files | {host.IMAGE: wrong}, self.hashes), self.assertRaises(ValueError):
                host.pin_image(A)
        with in_memory(self.files, self.hashes), host.scope():
            self.assertEqual(host.pin_image(CONTROL), DIGEST)
            with in_memory(self.files | {host.IMAGE: BINARY+b'?'}, self.hashes), self.assertRaises(ValueError):
                host.pin_image(B)
        data = self.files[A]
        for bad in (data | dict(order='3232'), data | dict(sha256=bank.DIGEST), data | dict(extra=1),
                    data | dict(sessions=data['sessions']*2), b'{"order":"2323",'+encode(data)[1:]):
            with in_memory(self.files | {A: bad}, self.hashes), self.assertRaises(ValueError):
                gate.load(A)

    def test_schedule_and_cli(self):
        """Simula la entrada fragmentada en las diez posiciones sin abrir puerto ni crear salidas."""
        before = bank.tide.coast.previous.state()
        files = {k: v for k, v in self.files.items() if k not in PLAN}
        streams = {(name, i): fragments(i, name) for name in PLAN for i in range(len(PLAN[name]))}

        def measure(port, image, name, order):
            self.assertEqual((port, image, order), ('OFFLINE', 'buoy.bin', host.OUTPUTS[name]))
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE), (order, PLAN[name]))
            self.assertIs(phase_host.report, host.report)
            for i, mode in enumerate(order):
                row = dict(index=i+1, mode=int(mode), status='started', trace=[], ph=[])
                with bank.tide.Stream(streams[name, i]) as stream, patch.object(phase_host, 'time', stream), \
                        patch.object(sign_wire, 'time', stream):
                    phase_host.session(stream, row, bank.CD)
                self.assertEqual(row, self.files[name]['sessions'][i])
            return 0

        with in_memory(files, self.hashes), patch.object(phase_host, 'run', side_effect=measure) as run:
            for name in PLAN:
                args = ['OFFLINE', host.IMAGE, name]
                self.assertEqual(host.main(args), 0)
                files[name] = self.files[name]
                with self.assertRaisesRegex(ValueError, 'sustituir'):
                    host.main(args)
                self.assertEqual(bank.tide.coast.previous.state(), before)
            files.pop(A)
            with self.assertRaisesRegex(ValueError, 'posterior'):
                host.main(['OFFLINE', host.IMAGE, A])
            files.pop(B)
            with self.assertRaises(FileNotFoundError):
                host.main(['OFFLINE', host.IMAGE, B])
            for image, name in (('otra/buoy.bin', A), ('focal.bin', A), (host.IMAGE, bank.A)):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, name])
            run.side_effect = RuntimeError('interrupcion')
            with self.assertRaisesRegex(RuntimeError, 'interrupcion'):
                host.main(['OFFLINE', host.IMAGE, A])
            self.assertEqual(run.call_count, 4)
        self.assertEqual(bank.tide.coast.previous.state(), before)
        self.assertIsNone(gate.coast._pins)

    def test_exclusive_output(self):
        """Si aparece una salida concurrente se detiene antes del acceso al dispositivo."""
        files = {k: v for k, v in self.files.items() if k not in PLAN}
        with in_memory(files, self.hashes), patch.dict('sys.modules', collect_dual=bank.CD), \
                patch.object(Path, 'open', autospec=True, side_effect=FileExistsError) as create, \
                patch.object(bank.CD.serial, 'Serial', create=True) as port:
            with self.assertRaises(FileExistsError):
                host.main(['OFFLINE', host.IMAGE, CONTROL])
            create.assert_called_once_with(Path(CONTROL), 'x')
            port.assert_not_called()


if __name__ == '__main__':
    unittest.main()
