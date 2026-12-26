# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas sinteticas de TONE en memoria. No se abre ningun dispositivo."""
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import balance_reader_test as base
import boundary_reader_test as bnd
import fine_host
import span_wire
import tone_host as host
import tone_metrics as metrics
import truth_reader_test as fixture

BINARY = b'prueba local TONE'
DIGEST = hashlib.sha256(BINARY).hexdigest()


def synthetic(index, control=False):
    """Genera una serie con exito conocido y un control un ciclo por encima de la meta."""
    groups = ([], [])
    for pair in range(44):
        arm = (0, 1, 1, 0)[pair % 4] ^ int(2 <= index <= 5)
        groups[arm].append(pair)
    direct = groups[0][:3] + groups[1][:5]
    rescued = groups[1][5]
    triples = {p: (1, 2, 27) for p in direct}
    triples[rescued] = (19, 3, 28)
    grants = set(range(8, 96))
    accepted = {8 + 2*p for p in direct} | {9 + 2*rescued}
    ending = b'TR1END count=44 err=0 calls=9 cycles=90 peak=10 self=1'
    extra = [bnd.EIGHT if index % 2 else bnd.FOUR, *fixture.rounds(triples), ending]
    original = fixture.y1

    def generate(idx, turn, i):
        """Los pilotos crudos difieren de los comunes con A y B activos."""
        values = list(span_wire.decode(original(idx, turn, i)[3:]))
        # Distingue barridos aun si su plan y las cuentas de signos coinciden.
        values[6] = idx + 1 + 10*int(control)
        values[8] = 9600000 + int(control and i == 95) if i else 0
        if i in grants:
            values[9] = (values[9] & ~2) | (2 * int(i == 9 + 2*rescued))
            values[13] = 80
            values[16:18] = (100, 200)
            values[20] = 300
            values[31:34] = (51, 152, 353)
            values[36:43] = (400, 454, 500, 555, 600, 2, 556)
        return fixture.packet(b'Y1', span_wire.BODY.pack(*values))

    with patch.object(fixture, 'GRANTS', grants), patch.object(fixture, 'ACCEPTED', accepted), \
            patch.object(fixture, 'y1', generate):
        lines = list(fixture.session(index, extra))
    for pos, line in enumerate(lines):
        if line.startswith(b'MASK '):
            keys = [word.split('=')[0] for word in line.decode().split()[1:]]
            lines[pos] = base.line('MASK', keys, m0_0=8, m0_2=88, m1_0=96, a00=8, a22=88, b22=9)
        if line.startswith(b'DUAL ') and not control:
            keys = [word.split('=')[0] for word in line.decode().split()[1:]]
            lines[pos] = base.line('DUAL', keys, two=95, count=95, min=9600000,
                                   max=9600000, total=95*9600000)
    return fixture.replay(index, lines, host.BoundaryRecords)


class ToneTests(unittest.TestCase):
    """Ejercita las fases y los vetos con los lectores y validadores reales."""

    @classmethod
    def setUpClass(cls):
        host.configure()
        cls.control = dict(order=host.CHECK_ORDER, sha256=DIGEST,
                           sessions=[synthetic(i, True) for i in range(2)])
        cls.series = dict(order=host.ORDER, sha256=DIGEST,
                          sessions=[synthetic(i) for i in range(8)])

    def test_shared_pilots(self):
        """La rama A nunca usa su T cruda en la tabla de signos ni en los fallos."""
        for i, row in enumerate(self.series['sessions']):
            c, ticks, arms, pairs, samples = metrics.validate(row, i, set())
            self.assertEqual((c['TR1'], c['Y1'], len(ticks), len(samples)), (22, 192, 95, 88))
            self.assertEqual([p['exito'] for p in pairs], [3, 6])
            self.assertEqual([p['crc_fallido'] for p in pairs], [41, 38])
            self.assertEqual(samples[0].delta(), (-49, -48, -44, 53, 54, 55))
            self.assertTrue(all(r.quality == (555, 600, 454, 200, 353, 100) for r in arms[0]))
            self.assertTrue(all(r.quality == (555, 556, 454, 152, 353, 51) for r in arms[1]))
            self.assertEqual([sum(r.outcome == 'rescatada' for r in arm) for arm in arms], [0, 1])
            self.assertGreater(metrics.truth.contrast(arms[1])[2], 0)
            with self.assertRaises(ValueError):
                metrics.measure(row, 7)

    def test_pair_outcomes(self):
        """Una doble directa vale una pareja y la segunda sola no rescata la primera."""
        row = fixture.replay(0, bnd.records(0), host.BoundaryRecords)
        row['mask'].update(m0_1=0, m0_2=10, a00=86, a22=10, b22=6)
        _, _, arms, pairs, quality = metrics.validate(row, 0, set())
        self.assertEqual(len(quality), 10)
        self.assertEqual([p['segunda_sola'] for p in pairs], [1, 1])
        self.assertEqual([p['ambas'] for p in pairs], [1, 0])
        self.assertEqual([p['rescatadas'] for p in pairs], [0, 1])
        self.assertEqual([p['exito'] for p in pairs], [3, 2])
        self.assertEqual(sum(r.outcome == 'sin_referencia' for arm in arms for r in arm), 2)
        self.assertEqual(sum(r.outcome == 'sin_confianza' for arm in arms for r in arm), 39)
        with self.assertRaises(ValueError):
            metrics.measure(row, 12)

    def test_thresholds(self):
        """Los empates y los valores ausentes no son votos favorables."""
        good = (-1, -1, -1, 1, 1, 1)
        self.assertTrue(metrics.favorable(good))
        self.assertFalse(metrics.favorable(()))
        for i in range(6):
            tie = good[:i] + (0,) + good[i+1:]
            self.assertFalse(metrics.favorable(tie))
            self.assertEqual(metrics.quality_decision(5, tie), i not in (2, 5))
        self.assertTrue(metrics.quality_decision(5, good))
        self.assertFalse(metrics.quality_decision(4, good))
        self.assertFalse(metrics.quality_decision(8, ()))
        self.assertTrue(metrics.pair_decision(5, 18))
        self.assertFalse(metrics.pair_decision(4, 18))
        self.assertFalse(metrics.pair_decision(5, 17))
        self.assertEqual(metrics.centers([(2, -1), (-1, 0)]), (0.5, -0.5))

    def test_vetoes(self):
        """Incluye reserva, cierre, transporte, SF6, mascara, memoria y contador de sondeo."""
        for name, key, value in (
                ('boundary', 'finish', 31), ('closure', 'cycles', 91), ('observer', 'format', 1),
                ('transport', 'damaged', 1), ('truth', 'self', False), ('mask', 'm1_1', 1),
                ('mask', 'a22', 87), ('mask', 'b22', 8), ('pool', 'got', 2),
                ('bank', 'bad', 1), ('dual', 'above', 1), ('batch', 'fallback', 1)):
            row = deepcopy(self.series['sessions'][0])
            row[name][key] = value
            with self.subTest(group=name, key=key), redirect_stdout(StringIO()), self.assertRaises(ValueError):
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

    def test_control_and_series(self):
        """Prueba ambos informes con un control lento y una serie valida sin repetirlo."""
        with patch.object(host, 'IMAGE') as local, patch.object(Path, 'read_text') as read, \
                redirect_stdout(StringIO()) as output:
            local.read_bytes.return_value = BINARY
            read.return_value = json.dumps(self.control)
            self.assertEqual(host.main([host.CONTROL]), 0)
            self.assertTrue(metrics.report(host.CONTROL))
            self.assertIn('excesos 2', output.getvalue())
            read.side_effect = [json.dumps(self.control), json.dumps(self.series)]
            self.assertTrue(metrics.report(host.SERIES))
            for expected in ('TR1 176/176', 'Y1 1536/1536', '760/760', 'positivas 8/8',
                             'Ventaja observada de B en parejas 24', 'Seleccion TONE PASS'):
                self.assertIn(expected, output.getvalue())
            read.side_effect = ['{"order":"23","order":"23"}']
            with self.assertRaisesRegex(ValueError, 'duplicado'):
                metrics.report(host.CONTROL)
            read.side_effect = [json.dumps(self.control | {'sha256': '0'*64})]
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                metrics.report(host.CONTROL)
            read.side_effect = [json.dumps(self.series)]
            with self.assertRaisesRegex(ValueError, 'orden'):
                metrics.report(host.CONTROL)

    def test_reuse_and_deadline(self):
        """Un solo ciclo excedido veta la serie y una copia no puede renombrarse."""
        with patch.object(host, 'IMAGE') as local, redirect_stdout(StringIO()) as output:
            local.read_bytes.return_value = BINARY
            copied = deepcopy(self.control['sessions'][0])
            copied.update(seconds=999)
            copied['truth']['cycles'] = copied['closure']['cycles'] = 89
            mixed = self.series | {'sessions': [copied, *self.series['sessions'][1:]]}
            self.assertFalse(metrics.audit(mixed, False, set()))
            self.assertIn('dentro del limite 759/760', output.getvalue())
            self.assertIn('Integridad TONE PASS 8/8', output.getvalue())
            # Incluso dos metadatos cambiados no permiten reutilizar el barrido.
            seen = set()
            self.assertTrue(metrics.audit(self.control, True, seen))
            self.assertFalse(metrics.audit(mixed, False, seen))
            self.assertIn('barrido Y1 ya utilizado', output.getvalue())
            self.assertIn('Integridad TONE FAIL 7/8', output.getvalue())
            self.assertIn('media8 N/D', output.getvalue())
            recycled = deepcopy(self.series['sessions'][0])
            recycled['index'] = 7
            rows = self.series['sessions'].copy()
            rows[6] = recycled
            self.assertFalse(metrics.audit(self.series | {'sessions': rows}, False, set()))
            self.assertIn('sesion 7 FAIL barrido Y1 ya utilizado', output.getvalue())
            self.assertFalse(metrics.audit(self.control | {'sessions': []}, True, set()))

    def test_capture_gate(self):
        """El sustituto de FOLLOW verifica que el control se exige antes de la serie."""
        def simulate(port, image, out, reader, validator, report):
            self.assertIs(reader, bnd.host.BoundaryRecords)
            self.assertIs(validator, bnd.host.validate)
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
                host.main(['OFFLINE', 'tone.bin', 'otra.json'])
            read.return_value = json.dumps(self.control | {'sessions': []})
            with self.assertRaisesRegex(ValueError, 'control previo'):
                host.main(['OFFLINE', 'tone.bin', host.SERIES])
            run.assert_not_called()
            read.return_value = json.dumps(self.control)
            for out in (host.CONTROL, host.SERIES):
                self.assertEqual(host.main(['OFFLINE', 'tone.bin', out]), 0)
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE), (host.ORDER, host.INVERSE))


if __name__ == '__main__':
    unittest.main()
