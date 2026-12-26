# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba la calidad COAST sobre sesiones sinteticas sin puerto ni datos de campo."""
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
from io import StringIO
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import coast_quality as q
import coast_reader_test as bank
from coast_scope import CONTROL, SERIES


A, B = SERIES


def asymmetric():
    """Incluye asignaciones unilaterales y geometrias distintas con decisiones validas."""
    return bank.synthetic(grants=set(bank.ALL)-{12, 13}, locks={9: -7, **dict.fromkeys(range(10, 18))},
                          secondary={10: 0, 11: 0, 12: 2, 13: 0, 14: 9, 15: 3, 16: 1},
                          masks={10: (2, 2), 11: (2, 7), 13: (0, 1)},
                          allocations={14: (0, 6, 1, 320), 16: (22, 6, 1, 80)})


class QualityTests(unittest.TestCase):
    """Los vetos tecnicos y los fallos de decodificacion conservan denominadores distintos."""

    @classmethod
    def setUpClass(cls):
        cls.files = bank.documents()

    def run_report(self, args, files=None):
        """El banco restaura su almacenamiento incluso si falla la admision conjunta."""
        with bank.in_memory(self.files if files is None else files), redirect_stdout(StringIO()) as out:
            status = q.main(args)
        self.assertIsNone(bank.scope._pins)
        return status, out.getvalue()

    def test_paths(self):
        """No se aceptan nombres antiguos, series parciales o carpetas distintas."""
        with patch.object(q.reader, 'evaluate', side_effect=AssertionError), \
                patch.object(q.reader, 'read_series', side_effect=AssertionError):
            for args in ([A], [B], [B, A], [A, A], [CONTROL, B], [A, 'otra/'+B],
                         ['pacedcheck.json'], ['paced_a.json', 'paced_b.json']):
                with self.subTest(args=args):
                    status, text = self.run_report(args)
                    self.assertEqual(status, 2)
                    self.assertIn('ambos bloques COAST en orden', text)
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas de calidad COAST'):
                q.self_test()

    def test_control(self):
        """Los dos controles solo producen tablas descriptivas y no abren la serie."""
        with patch.object(q.reader, 'evaluate', side_effect=AssertionError):
            status, text = self.run_report([CONTROL])
        self.assertEqual(status, 0)
        self.assertIn('calendario coastcheck verificadas 160/160', text)
        self.assertIn('identidades coastcheck verificadas 32/32', text)
        self.assertIn('Control tecnico COAST PASS sin dictamen de asociacion', text)
        for token in ('archivo coast_a', 'calidad ambos', 'cambios/edad_', 'Integridad para calidad'):
            self.assertNotIn(token, text)

    def test_control_veto(self):
        """Una segunda copia incompleta veta el control y bloquea los dos informes principales."""
        data = deepcopy(self.files[CONTROL])
        data['sessions'][1]['coast']['packets'].pop()
        files = self.files | {CONTROL: data}
        status, text = self.run_report([CONTROL], files)
        self.assertEqual(status, 2)
        self.assertIn('calendario coastcheck verificadas 80/160 excluidas 80', text)
        self.assertIn('Control tecnico COAST FAIL', text)
        with patch.object(q, 'analyze', side_effect=AssertionError):
            status, text = self.run_report([A, B], files)
        self.assertEqual(status, 2)
        self.assertIn('Diagnostico COAST no verificable.', text)
        self.assertNotIn('archivo coast_a', text)

    def test_intact(self):
        """Una serie integra sin intervencion no aporta evidencia sobre cambios efectivos."""
        with patch.object(q.reader, 'evaluate', wraps=q.reader.evaluate) as check:
            status, text = self.run_report([A, B])
        check.assert_called_once_with(Path(B))
        self.assertEqual(status, 0)
        for token in ('calendario ambos verificadas 640/640', 'identidades ambos verificadas 128/128',
                      'inicios ambos cambios 0 iguales naturales 640', 'calidad ambos/cambios todas pares 0/0 N/D',
                      'calidad ambos todas pares 640/640 medianas A 353 454 555 51 152 556 107.8125 1',
                      'recortes A B componentes 640 640 327680', 'Integridad para calidad COAST PASS 8/8'):
            self.assertIn(token, text)
        self.assertNotIn('coastcheck', text)
        for stem, inv in (('coast_a', '0011'), ('coast_b', '1100')):
            for n, bit in enumerate(inv):
                self.assertIn(f'reinicio {stem}/S{n+1} modo {2+n%2} inv {bit}', text)

    def test_veto_and_missing(self):
        """Ni la copia perdida ni el ultimo intento ausente se reemplazan con ceros."""
        a, b = (deepcopy(self.files[name]) for name in SERIES)
        a['sessions'][0] = asymmetric()
        a['sessions'][1]['transport']['packets'].pop()
        b['sessions'].pop()
        status, text = self.run_report([A, B], self.files | {A: a, B: b})
        self.assertEqual(status, 2)
        for token in ('calidad coast_a/S2 N/D', 'calidad coast_b/S4 N/D',
                      'calendario coast_b verificadas 240/320 excluidas 0 sin verificar 80',
                      'calendario ambos verificadas 480/640 excluidas 80 sin verificar 80',
                      'identidades ambos verificadas 96/128', 'calidad ambos todas pares 474/480',
                      'calidad ambos/cambios todas pares 2/8', 'Integridad para calidad COAST FAIL 6/8'):
            self.assertIn(token, text)
        self.assertNotIn('Integridad para calidad COAST PASS', text)

    def test_assigned(self):
        """Excluye la geometria desigual incluso con dos aceptaciones y mantiene las cuatro clases."""
        row = asymmetric()
        bank.host.validate(row, 0, A)
        session = q.analyze(A, 0, row)
        self.assertEqual((len(session.positions), len(session.controls), len(session.readings)), (96, 16, 74))
        changed = [r for r in session.slots if r.observation.changed]
        self.assertEqual([r.observation.outcome for r in changed], ['10', '10', '01', '00', '10', '01', '11', '11'])
        self.assertEqual([r.i for r in session.readings if r.observation.changed], [15, 17])
        for r in changed:
            if r.i not in (15, 17):
                self.assertEqual((r.a, r.b, r.delta), (None, None, None))
        with self.assertRaisesRegex(ValueError, 'sin doble asignacion'):
            q.summarize(changed)
        with redirect_stdout(StringIO()) as out:
            q.describe(session.name, [session], False)
        for token in ('ambas 76 solo_A 2 solo_B 1 ninguna 1 distinta 2 calidad 74',
                      'cambios 10 pares 0/3 N/D', 'cambios 01 pares 1/2', 'cambios 11 pares 1/2',
                      'cambios 00 pares 0/1 N/D', 'cambios A_fallo pares 1/1', 'cambios B_fallo pares 0/1'):
            self.assertIn(token, out.getvalue())

    def test_reference(self):
        """La calibracion no inicializa la edad y la referencia se renueva aun sin asignacion."""
        row = bank.synthetic(grants=set(bank.ALL)-{11}, accepted=(),
                             locks={7: 8, 8: None, 9: None, 10: None, 11: -7,
                                    **dict.fromkeys(range(12, 20)), 20: 0, 21: None, 22: None, 23: 11, 24: None})
        bank.host.validate(row, 0, A)
        session = q.analyze(A, 0, row)
        slots = {r.i: r for r in session.slots}
        self.assertIsNone(slots[10].age)
        self.assertEqual([slots[i].age for i in range(12, 20)], list(range(1, 9)))
        self.assertEqual([q.age_group(slots[i].age) for i in range(12, 20)],
                         ['1', '2-3', '2-3', '4-7', '4-7', '4-7', '4-7', '8+'])
        self.assertEqual((slots[22].age, slots[22].observation.previous), (2, 0))
        self.assertTrue(slots[22].observation.applied)
        self.assertFalse(slots[22].observation.changed)
        with redirect_stdout(StringIO()) as out:
            q.describe(session.name, [session], False)
        for token in ('sin antecedente 1 delta cero 1', 'cambios/edad_1 pares 2/2',
                      'cambios/negativo pares 8/8', 'cambios/positivo pares 1/1', 'cambios 00 pares 9/9'):
            self.assertIn(token, out.getvalue())

    def test_phases_and_quarters(self):
        """Los huecos a ambos lados de dos cuartos no alteran la fase ni los indices."""
        for index, phases in ((0, ((0, 0), (4, 3))), (1, ((2, 2), (6, 1)))):
            row = bank.synthetic(index, A, grants=set(bank.ALL)-{34, 79}, accepted=(),
                                 locks={8: -7, **dict.fromkeys(range(9, 104))})
            bank.host.validate(row, index, A)
            session = q.analyze(A, index, row)
            with redirect_stdout(StringIO()) as out:
                q.describe(session.name, [session], False)
            for phase, rv in phases:
                self.assertIn(f'cambios/F{phase}/RV{rv} pares 39/40', out.getvalue())
            for start, end, count in ((8, 31, 20), (32, 55, 19), (56, 79, 19), (80, 103, 20)):
                self.assertIn(f'cambios/PH{start}-{end} pares {count}/20', out.getvalue())

    def test_paired_metrics(self):
        """Orden inverso, medianas marginales iguales y una diferencia pareada no nula."""
        for index in (0, 2):
            row = bank.synthetic(index, A, locks={9: -7, 10: None, 11: None, 12: None},
                                 secondary={10: 9, 11: 1, 12: 1})
            for n, i in enumerate((10, 11, 12)):
                j, h = divmod(i-8, 2)
                # Se alteran ambas rondas y se rehacen los enlaces de los campos sinteticos.
                bank.change(row, i, 33, (351, 352, 350)[n])
                metrics = struct.pack('<6H', 350+n, 400+n, 540+n, 51+n, 151+n, 20+n)
                bank.edit(row, j, 8+28*h+4, metrics)
                bank.edit(row, j, 8+28*h+18, struct.pack('<H', n))
            bank.host.validate(row, index, A)
            session = q.analyze(A, index, row)
            changed = [r for r in session.readings if r.observation.changed]
            self.assertEqual([r.observation.outcome for r in changed], ['10', '11', '01'])
            self.assertEqual(changed[0].key, (0, 0, 1, 2, 80, 2, 224, 288, 0, 'AB' if index else 'BA'))
            stats = q.summarize(changed)
            self.assertEqual(stats, q.summarize(iter(changed)))
            self.assertEqual(stats['T01'], (351, 351, -1, (1, 0, 2)))
            self.assertEqual(stats['L'], (Fraction(1725, 16), Fraction(433, 4), Fraction(7, 16), (2, 0, 1)))
            self.assertEqual(q.summarize(changed[:2])['L'].delta, Fraction(-1, 16))
            self.assertEqual(stats['clip'], (1, 1, 0, (1, 1, 1)))
            self.assertEqual([stats[k].delta for k in ('T23', 'T11', 'D0', 'D1', 'D11')], [-53, -14, 1, 0, -535])


if __name__ == '__main__':
    unittest.main()
