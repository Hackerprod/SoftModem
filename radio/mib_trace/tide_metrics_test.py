# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba la auditoria TIDE con el banco de ambas rondas y almacenamiento en memoria."""
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
from io import StringIO
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import tide_metrics as t
import tide_reader_test as bank
from tide_reader_test import A, B, CONTROL


class MetricTests(unittest.TestCase):
    """Los controles tecnicos, el signo y la magnitud tienen criterios independientes."""

    @classmethod
    def setUpClass(cls):
        cls.files = bank.documents()
        cls.hashes = bank.historical_hashes(cls.files)

    def audit(self, name, expected, updates=None):
        """Ejecuta la misma entrada del CLI sin leer ficheros reales ni abrir dispositivos."""
        with bank.in_memory(self.files | (updates or {}), self.hashes), redirect_stdout(StringIO()) as out:
            status = t.main([name])
        self.assertEqual(status, expected, out.getvalue()[-500:])
        self.assertIsNone(bank.coast.scope._pins)
        return out.getvalue()

    def test_control(self):
        """Ni el control ni el primer bloque adelantan el dictamen de los dos bloques."""
        with patch.object(t.gate, 'evaluate', side_effect=AssertionError):
            control = self.audit(CONTROL, 0)
            block = self.audit(A, 0)
        self.assertIn('Control tecnico TIDE PASS', control)
        self.assertIn('Total A calendario 80/80', control)
        self.assertNotIn('tide_a', control)
        self.assertIn('Integridad TIDE PASS 4/4', block)
        self.assertIn('B sigue previsto', block)
        for text in (control, block):
            self.assertNotIn('Direccion', text)
            self.assertNotIn('Magnitud', text)

    def test_diagnostic(self):
        """El rechazo mantiene el veto. Ningun texto libre ni categoria invalida llega al informe."""
        row, _ = bank.replay(bank.host.TideRecords, b'CHECK ok=1\nREADY\ntexto_privado\n', 1)
        control = self.files[CONTROL] | dict(sessions=[self.files[CONTROL]['sessions'][0], row])
        text = self.audit(CONTROL, 2, {CONTROL: control})
        self.assertIn('Rechazo del lector imprimible start_ms 1000 records_ms 750 probe 0 c1 0 y1 0', text)
        self.assertIn('Integridad TIDE FAIL 1/2', text)
        self.assertNotIn('texto_privado', text)
        with patch.object(t.quality, 'analyze', side_effect=AssertionError):
            for name in (A, B):
                self.assertIn('Auditoria TIDE FAIL', self.audit(name, 2, {CONTROL: control}))
        row['diagnostic']['kind'] = 'texto_privado'
        text = self.audit(CONTROL, 2, {CONTROL: control})
        self.assertIn('Diagnostico de rechazo no verificable', text)
        self.assertNotIn('texto_privado', text)

    def test_joint(self):
        """Una serie integra con inicios iguales deja ambos criterios cientificos sin superar."""
        with patch.object(t.gate, 'evaluate', wraps=t.gate.evaluate) as evaluate:
            text = self.audit(B, 0)
        evaluate.assert_called_once_with(Path(B))
        for token in ('calendario Total verificadas 640/640', 'identidades Total verificadas 128/128',
                      'Total B calendario 320/320', 'Integridad TIDE PASS 8/8', 'Direccion FAIL',
                      'Magnitud FAIL saldo absoluto 0 umbral 67/640', '96/286', '9600000',
                      'Y1 1664/1664 C1 768/768', 'tide_a/S1 A F4-F0 estratos inicial final comunes 4 4 4',
                      'tide_b/S2 B F6-F2 estratos inicial final comunes 4 4 4',
                      'Total A reinicios comparables 8/8', 'acierto-agotamiento combinaciones 160 separacion 0.5'):
            self.assertIn(token, text)
        self.assertNotIn('tidecheck', text)
        for stem in ('tide_a', 'tide_b'):
            for i in (1, 2):
                for arm in ('A', 'B'):
                    self.assertIn(f'{stem}/S{i+2} menos {stem}/S{i} {arm} todas estratos inicial final comunes '
                                  '8 8 8 lecturas comunes 80 80 cambio 0 0 0 0 0 0 0', text)

    def test_veto_and_missing(self):
        """No se desplaza un cruce ni se imputan parejas al faltar una sesion o una copia."""
        a, b = (deepcopy(self.files[name]) for name in (A, B))
        a['sessions'][1]['coast']['packets'].pop()
        b['sessions'].pop()
        with patch.object(t.base, 'direction', side_effect=AssertionError):
            text = self.audit(B, 2, {A: a, B: b})
        for token in ('Integridad TIDE FAIL 6/8', 'Direccion y magnitud sin evaluar',
                      'calendario Total verificadas 480/640 excluidas 80 sin verificar 80',
                      'identidades Total verificadas 96/128', 'Total A calendario 240/320',
                      'tide_a/S2 A sin verificar NA', 'tide_b/S4 B calendario 0/40 NA',
                      'tide_a/S4 menos tide_a/S2 NA', 'tide_b/S4 menos tide_b/S2 NA'):
            self.assertIn(token, text)
        self.assertNotIn('Magnitud PASS', text)

    def test_classification(self):
        """Una ruta sin agotamientos puede tener ausencias y no alcanzar el pleno."""
        grants = set(bank.coast.ALL)-{12}
        row = bank.synthetic(grants=grants, accepted=grants, locks={9: -7, 10: None, 11: None, 12: None},
                             secondary={10: 9, 11: 9, 12: 1}, allocations={11: (0, 6, 1, 320)})
        a = self.files[A] | dict(sessions=[row, *self.files[A]['sessions'][1:]])
        text = self.audit(A, 0, {A: a})
        for token in ('tide_a/S1 A sin agotamiento aciertos agotamientos ausentes 79 0 1 de 80 pleno no',
                      'tide_a/S1 B con agotamiento aciertos agotamientos ausentes 78 2 0 de 80 pleno no',
                      'tide_a/S1 A acierto-agotamiento combinaciones 0 separacion N/D',
                      'calidad tide_a/S1/cambios todas pares 1/3', 'cambios/edad_1 pares 1/1',
                      'cambios/edad_2-3 pares 0/2', 'cambios/F0/RV0 pares 1/2',
                      'cambios/BA pares 1/2', 'cambios/paridad_0 pares 1/2', 'cambios/PH8-31 pares 1/3'):
            self.assertIn(token, text)
        self.assertEqual(t.classification(dict(verificadas=80, agotada_A=0, A=0), 'A'), 'sin asignaciones NA')

    def test_equal_weights(self):
        """Dos estratos con dos y un cruces respectivamente pesan lo mismo. Un tercero queda fuera."""
        row = bank.synthetic(locks={8: -7, **dict.fromkeys(range(9, 104))})
        for i, scores in ((10, (555, 52, 151)), (26, (559, 52, 151)), (28, (553, 51, 153))):
            bank.coast.edit(row, (i-8)//2, 16, struct.pack('<3H', *scores))
        t.gate.validate(row, 0, A)
        s = t.quality.analyze(t.gate.original(A), 0, row)
        r = {v.i: v for v in s.readings}
        misses, hits = [r[36], r[12], r[15]], [r[10], r[26], r[28]]
        c = t.contrast(misses, hits, 'b', separation=True)
        self.assertEqual((c.strata, c.counts, c.combinations), ((3, 2, 2), (2, 3), 3))
        self.assertEqual((c.delta['T11'], c.score['T11']), (0, Fraction(3, 8)))
        self.assertEqual((c.delta['L'], c.score['L']), (Fraction(7, 32), Fraction(1, 2)))
        self.assertEqual((c.delta['D0'], c.score['D0']), (Fraction(1, 2), Fraction(1, 4)))
        self.assertEqual(t.contrast(hits, misses, 'b').delta['L'], Fraction(-7, 32))
        self.assertEqual(t.contrast(misses, hits, 'a', separation=True).score['T11'], Fraction(1, 2))
        with self.assertRaises(ValueError):
            t.contrast(hits, misses, 'a', separation=True)
        with self.assertRaises(ValueError):
            t.contrast(s.controls, hits, 'a')
        self.assertIsNone(t.contrast([r[10]], [r[23]], 'b').delta['L'])
        phase = t.contrast([r[10]], [r[23], r[11], r[17]], 'b', phases=True)
        self.assertEqual((phase.strata, phase.counts, phase.delta['L']), ((1, 3, 1), (1, 1), Fraction(1, 8)))

    def test_thresholds(self):
        """Separa el umbral de cinco sesiones del de 67 posiciones y conserva los dos signos."""
        for gains, factor, direction, magnitude in (
                ((14, 13, 13, 0, 13, 13, 0, 0), 1, 'PASS B-A positivo', 'FAIL'),
                ((15, 13, 13, 0, 13, 13, 0, 0), -1, 'PASS B-A negativo', 'PASS'),
                ((17, 17, 0, 0, 17, 16, 0, 0), 1, 'FAIL', 'PASS')):
            rows = []
            for j, n in enumerate(gains):
                name, i = (A, B)[j//4], j % 4
                targets = [k for k in range(8, 104) if not bank.coast.old.control(k)][:n]
                row = bank.synthetic(i, name, locks={8: 3, **dict.fromkeys(range(9, 104))},
                                     accepted=targets if factor < 0 else (),
                                     secondary=dict.fromkeys(targets, 9 if factor < 0 else 1))
                t.gate.validate(row, i, name)
                rows.extend(t.quality.analyze(t.gate.original(name), i, row).positions)
            with redirect_stdout(StringIO()) as out:
                t.verdict(rows)
            self.assertIn('Direccion '+direction, out.getvalue())
            self.assertIn(f'Magnitud {magnitude} saldo absoluto {sum(gains)}', out.getvalue())

    def test_invalid_input(self):
        """Los documentos historicos y una bateria sin pruebas nunca acreditan TIDE."""
        self.assertIn('Auditoria TIDE FAIL', self.audit(bank.coast.CONTROL, 2))
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                t.self_test()


if __name__ == '__main__':
    unittest.main()
