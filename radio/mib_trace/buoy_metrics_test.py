# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrasta el informe de BUOY con FOCAL sobre el mismo banco sintetico privado."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from io import StringIO
import unittest
from unittest.mock import patch

import buoy_metrics as metrics
import buoy_reader_test as fixture
from buoy_reader_test import A, B, CONTROL, bank, with_memory
import focal_metrics as focal
import focal_metrics_test as sample


class MetricsTests(unittest.TestCase):
    """La identidad del control, los denominadores y los vetos se comprueban por separado."""

    @classmethod
    def setUpClass(cls):
        cls.files = fixture.documents()
        cls.hashes = fixture.historical_hashes(cls.files)

    def audit(self, name, expected=0, updates=None):
        """Aplica la interfaz publica y exige la restauracion del contexto anterior."""
        before = focal.gate, focal.trial, getattr(focal, 'print', None)
        files = self.files | (updates or {})
        with fixture.in_memory(files, self.hashes), redirect_stdout(StringIO()) as out:
            code = metrics.main([name])
        self.assertEqual(code, expected, out.getvalue()[-500:])
        self.assertEqual((focal.gate, focal.trial, getattr(focal, 'print', None)), before)
        self.assertIsNone(metrics.gate.coast._pins)
        return out.getvalue()

    def test_partial_reports(self):
        """Los controles y el primer bloque no deciden el contraste de los ocho intentos."""
        with patch.object(focal, 'verdict', side_effect=AssertionError), \
                patch.object(focal.tide, 'verdict', side_effect=AssertionError):
            control = self.audit(CONTROL)
            block = self.audit(A)
        self.assertIn('Integridad BUOY PASS 2/2', control)
        self.assertIn('Control tecnico BUOY PASS', control)
        self.assertIn('Y1 416/416 C1 192/192 F1 64/64 SF5 208/208 SF6 208/208 PROBE 8/8', control)
        self.assertIn('Memoria buoycheck/S2 bytes pila receptor trabajador heap inicial mayor bloque '
                      '1500 1000 9000 1300 admitida', control)
        self.assertIn('Integridad BUOY PASS 4/4', block)
        self.assertIn('F1 128/128', block)
        self.assertIn('B sigue previsto', block)
        self.assertNotIn('buoycheck', block)
        for text in (control, block):
            self.assertIn('95 prefijos de 96 y 45 de 104', text)
            for token in ('Contraste ulterior', 'Discordancia universal', 'Magnitud', 'FOCAL', 'buoy_b'):
                self.assertNotIn(token, text)

    def test_report_equivalence(self):
        """Compara todas las lineas con FOCAL, incluidas diferencias de pilotos y dispersion."""
        a, b = (deepcopy(self.files[name]) for name in (A, B))
        a['sessions'][0] = with_memory(sample.missing(
            0, bank.A, {8: (4, 1), 10: (0, 1), 11: (7, 1), 12: (2, 2), 13: (4, 2)}))
        b['sessions'][0] = with_memory(sample.missing(0, bank.B, {13: (2, 1)}))
        bank.set_measure(a['sessions'][0], 12, 'both', merit=-10, margin=0, tie=True)
        grants = set(bank.ALL)-{12}
        a['sessions'][1] = with_memory(sample.changed_quality(
            [10], 1, bank.A, grants=grants, accepted=grants, locks={9: -7, 10: None, 11: None, 12: None},
            secondary={10: 9, 11: 9, 12: 1}, allocations={11: (0, 6, 1, 320)}))
        updates = {A: a, B: b}
        text = self.audit(B, updates=updates)
        self.assertIn('Integridad BUOY PASS 8/8', text)
        self.assertIn('Y1 1664/1664 C1 768/768 F1 256/256', text)
        self.assertIn('calendario Total verificadas 640/640', text)
        self.assertIn('identidades Total verificadas 128/128', text)
        self.assertIn('refutada por coincidencia', text)
        self.assertIn('Contraste ulterior justificado lecturas posiciones reinicios 4 2 2', text)
        self.assertIn('dT11 dL +0.030000 -0.002500', text)
        self.assertIn('negativo con CFI distinto de 1 1', text)
        self.assertIn('Sesiones B con_cuarto previstos 12 admitidos 12', text)
        self.assertIn('96/286', text)
        self.assertNotIn('buoycheck', text)
        # Las imagenes sinteticas tienen huellas diferentes pero las lecturas son identicas.
        files = self.files | updates
        prior = files | {base: files[name] | dict(sha256=bank.DIGEST) for name, base in fixture.BASE.items()}
        with bank.in_memory(prior, self.hashes[0]), redirect_stdout(StringIO()) as out:
            self.assertEqual(focal.main([bank.B]), 0)
        expected = out.getvalue().replace('FOCAL', 'BUOY').replace('focal_', 'buoy_')
        expected = expected.replace(bank.DIGEST, fixture.DIGEST)
        result = [line for line in text.splitlines() if not line.startswith(('Memoria ', 'Instrumento '))]
        self.assertEqual(result, expected.splitlines())

    def test_missing_session_and_memory_veto(self):
        """Los vetos conservan su posicion aunque el control o la otra ruta tengan aciertos."""
        a = deepcopy(self.files[A])
        a['sessions'][1]['dual']['stack'] = 0
        b = self.files[B] | dict(sessions=self.files[B]['sessions'][:-1])
        with patch.object(focal, 'verdict', side_effect=AssertionError), \
                patch.object(focal.tide, 'verdict', side_effect=AssertionError):
            text = self.audit(B, 2, {A: a, B: b})
        for key in ('Integridad BUOY FAIL 6/8', 'F1 192/256', 'Solo descriptivo',
                    'calendario Total verificadas 480/640 excluidas 80 sin verificar 80',
                    'identidades Total verificadas 96/128', 'Memoria buoy_a/S2 sin verificar',
                    'buoy_a/S2 exclusion pila BUOY invalida', 'Instrumento buoy_b/S4 sin registro'):
            self.assertIn(key, text)
        self.assertNotIn('Contraste ulterior', text)
        self.assertNotIn('F1 buoy_a/S2 comparaciones', text)

    def test_boot_and_incomplete_control(self):
        """El arranque fallido y la perdida de una sola copia F1 vetan el control entero."""
        data = deepcopy(self.files[CONTROL])
        data['sessions'][0] = fixture.boot(0)
        data['sessions'][1]['focal']['packets'].pop()
        updates = {CONTROL: data}
        text = self.audit(CONTROL, 2, updates)
        self.assertIn('Integridad BUOY FAIL 0/2', text)
        self.assertIn('fallo de arranque ERR init=-42', text)
        self.assertIn('paquetes registrados C1 F1 Y1 0 0 0', text)
        self.assertIn('paquetes registrados C1 F1 Y1 96 31 208', text)
        self.assertIn('F1 0/64', text)
        for name in (A, B):
            self.assertIn('Auditoria BUOY FAIL', self.audit(name, 2, updates))

    def test_privacy_and_input_errors(self):
        """No se imprime texto de una linea rechazada, de un estado libre ni de un contador falso."""
        data = deepcopy(self.files[CONTROL])
        hidden = 'texto_privado'
        data['sessions'][0] = bank.replay(b'CHECK ok=1\nREADY\ntexto_privado\n', 0, bank.CONTROL, catch=True)
        data['sessions'][1].update(status=hidden, mib=dict(stack_min=hidden))
        text = self.audit(CONTROL, 2, {CONTROL: data})
        self.assertNotIn(hidden, text)
        self.assertIn('Rechazo del lector imprimible', text)
        self.assertIn('Auditoria BUOY FAIL', self.audit(bank.CONTROL, 2))
        self.assertIn('Auditoria BUOY FAIL', self.audit(A, 2, {A: b'{}'}))
        self.assertIn('Auditoria BUOY FAIL', self.audit(CONTROL, 2, {bank.CONTROL: b'{}'}))
        with redirect_stderr(StringIO()):
            self.assertEqual(metrics.main([]), 2)
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            self.assertRaisesRegex(ValueError, 'sin pruebas', metrics.self_test)


if __name__ == '__main__':
    unittest.main()
