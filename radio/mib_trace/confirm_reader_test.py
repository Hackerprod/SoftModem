# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba CONFIRM en memoria con mensajes sinteticos y sin abrir dispositivos."""
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import balance_metrics as balance
import boundary_host
import boundary_reader_test as bnd
import confirm_host as host
import confirm_metrics as metrics
import fine_host
import scratch_pairs
import span_wire
import tone_reader_test as fixture
import truth_metrics as truth
import truth_reader_test as wire

BINARY = b'imagen local de prueba CONFIRM'
DIGEST = hashlib.sha256(BINARY).hexdigest()


def change_y1(row, i, field, value):
    """Modifica ambas copias con CRC correcto y vuelve a construir todos los grupos."""
    sweep = span_wire.Sweep()
    for n, text in enumerate(row['transport']['packets']):
        packet = text.encode('ascii')
        if n % host.SLOTS == i:
            values = list(span_wire.decode(packet))
            values[field] = value
            packet = wire.packet(b'Y1', span_wire.BODY.pack(*values))[3:]
        sweep.add(packet)
    row.update(sweep.finish(host.SLOTS, 0), transport=sweep.transport)


def change_signs(row, triple):
    """Sustituye solo las referencias presentes por otra medida valida en ambas rondas."""
    saved = row['truth']
    changed = {i: triple for i, data in enumerate(saved['pairs']) if data != truth.MISSING}
    saved['packets'] = [line[4:].decode('ascii') for line in wire.rounds(changed)]
    for i in changed:
        saved['pairs'][i] = list(triple)


class ConfirmTests(unittest.TestCase):
    """Contrasta los dos planes, los umbrales y las clases de cobertura."""

    @classmethod
    def setUpClass(cls):
        host.configure()
        # El generador codifica pilotos distintos en ambas rutas y 88 asignaciones fiables.
        cls.control = dict(order=host.CHECK_ORDER, sha256=DIGEST,
                           sessions=[fixture.synthetic(i, True) for i in range(2)])
        cls.series = dict(order=host.ORDER, sha256=DIGEST,
                          sessions=[fixture.synthetic(i) for i in range(8)])

    def test_reader_equivalence(self):
        """Los ocho reinicios conservan exactamente la lectura anterior y sus rechazos."""
        for index in range(8):
            with self.subTest(index=index):
                row = wire.replay(index, bnd.records(index), host.BoundaryRecords)
                expected = wire.replay(index, bnd.records(index), boundary_host.BoundaryRecords)
                self.assertEqual(row, expected)
                self.assertEqual(host.validate(row, index), boundary_host.validate(expected, index))
        bad = [bnd.FOUR, wire.tr1(1, 0, corrupt=True)]
        self.assertEqual(bnd.partial(bad, host.BoundaryRecords), bnd.partial(bad))
        self.assertIs(bnd.partial(bad, host.BoundaryRecords)[2][0], ValueError)

    def test_original_pilots_and_signs(self):
        """A conserva los tres pilotos crudos aun sin referencia de signos."""
        for i, row in enumerate(self.series['sessions']):
            c, ticks, arms, pairs, quality = metrics.validate(row, i, set())
            self.assertEqual((c, len(ticks), len(quality)),
                             (Counter(TR1=22, Y1=192, pares=44, SF5=96, SF6=96, PROBE=4, dt=95), 95, 88))
            self.assertEqual(quality[0].delta(), (-49, -48, 53, 54, 55, -44))
            self.assertEqual([p['exito'] for p in pairs], [3, 6])
            self.assertEqual([p['crc_fallido'] for p in pairs], [41, 38])
            self.assertTrue(all(r.quality == (500, 600, 400, 200, 300, 100) for r in arms[0]))
            self.assertTrue(all(r.quality == (555, 556, 454, 152, 353, 51) for r in arms[1]))
            self.assertEqual([sum(r.outcome == 'sin_referencia' for r in arm) for arm in arms], [19, 16])
            self.assertGreater(truth.contrast(arms[1])[2], 0)
            self.assertEqual(truth.signs([arms[1][0]]), (1, 1, 56, 2, 1, 53, 27))
            with self.assertRaises(ValueError):
                metrics.measure(row, 7)

    def test_pair_coverage(self):
        """Distingue doble directa, rescate, segunda sin suma y ausencia de asignacion."""
        row = wire.replay(0, bnd.records(0), host.BoundaryRecords)
        row['mask'].update(m0_1=0, m0_2=10, a00=86, a22=10, b22=6)
        _, _, arms, pairs, quality = metrics.validate(row, 0, set())
        self.assertEqual(len(quality), 10)
        self.assertEqual([p['segunda_sola'] for p in pairs], [1, 1])
        self.assertEqual([p['ambas'] for p in pairs], [1, 0])
        self.assertEqual([p['rescatadas'] for p in pairs], [0, 1])
        self.assertEqual([p['exito'] for p in pairs], [3, 2])
        self.assertEqual(sum(r.outcome == 'sin_confianza' for arm in arms for r in arm), 39)
        self.assertEqual(sum(bool(r.quality) for arm in arms for r in arm), 5)
        self.assertEqual(sum(r.rate is not None for arm in arms for r in arm), 2)
        with self.assertRaises(ValueError):
            metrics.measure(row, 12)

    def test_balance(self):
        """Las fallidas sin referencia aportan cruces y los estratos puros quedan separados."""
        row = deepcopy(self.series['sessions'][0])
        # La primera directa de A queda aislada por K y cambia solo su propia asignacion.
        change_y1(row, 8, 13, 88)
        metrics.validate(row, 0, set())
        groups = scratch_pairs.strata(row)
        self.assertEqual(balance.readings(groups, 0),
                         Counter(planned=22, hits=3, misses=19, absent=0, strata=2, mixed=1))
        self.assertEqual(balance.balance(groups, 0, 0), (Counter(tie=38), 0))
        self.assertEqual(balance.balance(groups, 1, 0), (Counter(tie=85), 0))
        with redirect_stdout(StringIO()) as out:
            metrics.report_balance([groups] + [None]*7)
        for text in ('1 A 2 19 1 0', '1 B 5 17 0 0', '2 B N/D N/D N/D N/D', 'media 8/8 N/D'):
            self.assertIn(text, out.getvalue())

    def test_thresholds(self):
        """Las seis coordenadas de SPAN y ambas condiciones de parejas son vinculantes."""
        good = (-1, -1, 1, 1, 1, -1)
        self.assertTrue(metrics.favorable(good))
        self.assertFalse(metrics.favorable(()))
        for i in range(6):
            tie = good[:i] + (0,) + good[i+1:]
            self.assertFalse(metrics.favorable(tie))
            self.assertEqual(metrics.quality_decision(5, tie), i not in (4, 5))
        self.assertTrue(metrics.quality_decision(5, good))
        self.assertFalse(metrics.quality_decision(4, good))
        self.assertFalse(metrics.quality_decision(8, ()))
        self.assertTrue(metrics.pair_decision(5, 18))
        self.assertFalse(metrics.pair_decision(4, 18))
        self.assertFalse(metrics.pair_decision(5, 17))
        self.assertEqual(metrics.centers([(2, -1), (-1, 0)]), (0.5, -0.5))

    def test_vetoes(self):
        """Las dos rondas y los controles heredados bloquean por separado."""
        for group, key, value in (
                ('boundary', 'finish', 31), ('closure', 'cycles', 91), ('observer', 'format', 1),
                ('transport', 'damaged', 1), ('truth', 'self', False), ('mask', 'm1_1', 1),
                ('mask', 'a22', 87), ('mask', 'b22', 8), ('pool', 'got', 2),
                ('bank', 'bad', 1), ('dual', 'above', 1), ('batch', 'fallback', 1),
                ('grid', 'mhz', 239), ('si', 'si_errors', 1), ('full', 'conflict0', 1)):
            row = deepcopy(self.series['sessions'][0])
            row[group][key] = value
            with self.subTest(group=group, key=key), redirect_stdout(StringIO()), self.assertRaises(ValueError):
                metrics.validate(row, 0, set())
        for group, key, value in (('probe', 'alt', 250000), ('ruse', 'fail', 1), ('span', 'b', 1)):
            row = deepcopy(self.series['sessions'][0])
            row[group][0][key] = value
            with self.subTest(group=group), self.assertRaises(ValueError):
                metrics.validate(row, 0, set())
        for group in ('transport', 'truth'):
            row = deepcopy(self.series['sessions'][0])
            row[group]['packets'].pop()
            with self.subTest(group=group), self.assertRaises(ValueError):
                metrics.validate(row, 0, set())
        for field, value in ((43, 0), (5, 3), (3, 3)):
            row = deepcopy(self.series['sessions'][0])
            change_y1(row, 8, field, value)
            with self.subTest(field=field), self.assertRaises(ValueError):
                metrics.validate(row, 0, set())

    def test_control_and_series(self):
        """La serie pasa con las ocho sesiones y el control excedido sigue siendo tecnico."""
        with patch.object(host, 'IMAGE') as local, patch.object(Path, 'read_text') as read, \
                redirect_stdout(StringIO()) as output:
            local.read_bytes.return_value = BINARY
            read.return_value = json.dumps(self.control)
            self.assertEqual(host.main([host.CONTROL]), 0)
            self.assertIn('excesos 2', output.getvalue())
            read.side_effect = [json.dumps(self.control), json.dumps(self.series)]
            self.assertTrue(metrics.report(host.SERIES))
            for text in ('TR1 44/44', 'Y1 384/384', 'TR1 176/176', 'Y1 1536/1536', '760/760',
                         'positivas 8/8', 'Ventaja observada de B en parejas 24', 'Seleccion CONFIRM PASS'):
                self.assertIn(text, output.getvalue())
            read.side_effect = ['{"order":"23","order":"23"}']
            with self.assertRaisesRegex(ValueError, 'duplicado'):
                metrics.report(host.CONTROL)
            read.side_effect = [json.dumps(self.control | {'sha256': '0'*64})]
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                metrics.report(host.CONTROL)
            read.side_effect = [json.dumps(self.series)]
            with self.assertRaisesRegex(ValueError, 'orden'):
                metrics.report(host.CONTROL)

    def test_independent_controls(self):
        """Veta una referencia vacia, una orientacion incorrecta y una sesion ausente."""
        with patch.object(host, 'IMAGE') as local, redirect_stdout(StringIO()) as out:
            local.read_bytes.return_value = BINARY
            empty = deepcopy(self.control)
            change_signs(empty['sessions'][0], (0, 56, 0))
            self.assertFalse(metrics.audit(empty, True, set()))
            self.assertIn('Reinicios con referencia util 1/2', out.getvalue())
            self.assertIn('Orientacion de directas verificadas PASS', out.getvalue())
            wrong = deepcopy(self.control)
            for row in wrong['sessions']:
                change_signs(row, (28, 0, 29))
            self.assertFalse(metrics.audit(wrong, True, set()))
            self.assertIn('Orientacion de directas verificadas FAIL', out.getvalue())
            self.assertFalse(metrics.audit(self.control | {'sessions': []}, True, set()))

    def test_reuse_and_deadline(self):
        """Un ciclo excedido veta la serie y cambiar metadatos no oculta una copia."""
        with patch.object(host, 'IMAGE') as local, redirect_stdout(StringIO()) as output:
            local.read_bytes.return_value = BINARY
            copied = deepcopy(self.control['sessions'][0])
            copied.update(seconds=999)
            copied['truth']['cycles'] = copied['closure']['cycles'] = 89
            mixed = self.series | {'sessions': [copied, *self.series['sessions'][1:]]}
            self.assertFalse(metrics.audit(mixed, False, set()))
            self.assertIn('dentro del limite 759/760', output.getvalue())
            self.assertIn('Integridad CONFIRM PASS 8/8', output.getvalue())
            seen = set()
            self.assertTrue(metrics.audit(self.control, True, seen))
            self.assertFalse(metrics.audit(mixed, False, seen))
            self.assertIn('barrido Y1 ya utilizado', output.getvalue())
            self.assertIn('Integridad CONFIRM FAIL 7/8', output.getvalue())
            self.assertIn('media8 N/D', output.getvalue())
            recycled = deepcopy(self.series['sessions'][0])
            recycled['index'] = 7
            rows = self.series['sessions'].copy()
            rows[6] = recycled
            self.assertFalse(metrics.audit(self.series | {'sessions': rows}, False, set()))
            self.assertIn('sesion 7 FAIL barrido Y1 ya utilizado', output.getvalue())

    def test_capture_gate(self):
        """El sustituto de FOLLOW comprueba orden e inversion sin abrir un puerto."""
        def simulate(port, image, out, reader, validator, report):
            self.assertIs(reader, boundary_host.BoundaryRecords)
            self.assertIs(validator, boundary_host.validate)
            self.assertEqual(fine_host.ORDER, host.OUTPUTS[out])
            self.assertEqual(fine_host.INVERSE, host.INVERSE[:len(fine_host.ORDER)])
            return 0

        with patch.object(host.follow_host, 'run', side_effect=simulate) as run, \
                patch.object(host, 'IMAGE') as local, patch.object(Path, 'read_text') as read, \
                patch.object(Path, 'read_bytes') as binary:
            local.read_bytes.return_value = BINARY
            binary.return_value = b'otra'
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['OFFLINE', 'otra.bin', host.CONTROL])
            binary.return_value = BINARY
            with self.assertRaises(ValueError):
                host.main(['OFFLINE', 'confirm.bin', 'otra.json'])
            read.return_value = json.dumps(self.control | {'sessions': []})
            with self.assertRaisesRegex(ValueError, 'control previo'):
                host.main(['OFFLINE', 'confirm.bin', host.SERIES])
            run.assert_not_called()
            read.return_value = json.dumps(self.control)
            for out in (host.CONTROL, host.SERIES):
                self.assertEqual(host.main(['OFFLINE', 'confirm.bin', out]), 0)
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE), (host.ORDER, host.INVERSE))


if __name__ == '__main__':
    unittest.main()
