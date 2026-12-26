# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas sinteticas del calendario y los cambios de calidad de COAST."""
from contextlib import redirect_stdout
from fractions import Fraction
from io import StringIO
import struct
import unittest

import coast_reader_test as source
import coast_temporal as temporal


class TemporalTests(unittest.TestCase):
    """Construye las dos rondas en memoria y usa la validacion comun antes de emparejar."""

    @classmethod
    def setUpClass(cls):
        row = source.synthetic(locks={9: 2, **dict.fromkeys(range(10, 17)), 57: 2, **dict.fromkeys(range(58, 63))},
                               grants=set(source.ALL)-{12, 61}, accepted={10, 59, 13, 14, 15},
                               secondary={10: 9, 58: 1, 11: 1, 59: 9, 12: 1, 61: 9, 14: 0, 15: 9, 60: 0},
                               allocations={15: (22, 6, 1, 80)})
        # Cambios de dispersion menores que una unidad C1 y de signo opuesto.
        for i, scores in ((10, (554, 51, 152)), (58, (555, 52, 151)),
                          (11, (556, 51, 152)), (59, (555, 50, 153))):
            source.edit(row, (i-8)//2, 16+28*(i % 2), struct.pack('<3H', *scores))
        source.host.validate(row, 0, source.A)
        cls.row = row
        cls.positions = temporal.reader.positions(source.A, 0, row, None)
        cls.pairs = temporal.match(cls.positions, row)

    def test_matching(self):
        """No se desplaza la pareja por huecos ni se admite un cambio de estrato."""
        self.assertEqual([(x.i, y.i) for x, y in self.pairs],
                         [(i, i+48) for i in range(8, 56) if not source.old.control(i)])
        positions = self.positions.copy()
        positions[50] = positions[50]._replace(order='AB')
        span = self.row['span'].copy()
        span[58] = span[58] | {'parity': 1-span[58]['parity']}
        for plan, row in ((positions, self.row), (self.positions[:-1], self.row),
                          (self.positions, self.row | {'span': span})):
            with self.assertRaises(ValueError):
                temporal.match(plan, row)

    def test_coverage(self):
        """Las ausencias cuentan en el calendario y las geometrias distintas salen solo de calidad."""
        a, _, _ = temporal.compare((x.a, y.a) for x, y in self.pairs)
        b, _, _ = temporal.compare((x.b, y.b) for x, y in self.pairs)
        keys = ('pares', '10', '01', '00', 'ambas', 'iguales', 'igual_10', 'igual_01', 'igual_00')
        self.assertEqual([a[k] for k in keys], [40, 4, 1, 35, 38, 38, 3, 1, 34])
        self.assertEqual([b[k] for k in keys], [40, 3, 1, 36, 38, 37, 2, 1, 34])
        self.assertEqual([b[k] for k in ('favor_T11', 'favor_L', 'empate_T11', 'empate_L')], [2, 2, 1, 1])
        self.assertEqual(a['empate_L'], 4)
        self.assertEqual(temporal.compare([])[1:], (None, None))

    def test_exact(self):
        """Las medianas incluyen los fallos dobles y conservan los pesos 224 y 288."""
        x, y = self.pairs[0]
        u, v = self.pairs[6]
        self.assertEqual(temporal.compare([(x.b, y.b)])[1:], (Fraction(1, 10000), Fraction(-1, 80000)))
        self.assertEqual(temporal.compare([(x.b, y.b), (u.b, v.b)])[1:],
                         (Fraction(1, 20000), Fraction(-1, 160000)))
        with self.assertRaises(ValueError):
            temporal.dispersion(self.pairs[2][0].a)

    def test_reports(self):
        """El control no suma votos y un veto deja sus cuarenta parejas sin verificar."""
        files = source.documents()
        files[source.A]['sessions'][0] = self.row

        def audit(name, ok):
            with source.in_memory(files), redirect_stdout(StringIO()) as output:
                self.assertIs(temporal.report(name), ok)
            return output.getvalue()

        control = audit(source.CONTROL, True)
        self.assertIn('Total A calendario 80/80', control)
        self.assertNotIn(source.A, control)
        result = audit(source.B, True)
        for text in ('Total A calendario 320/320', 'Total B igual geometria 317',
                     'lock 00 A calendario 5/5', 'lock 01 B calendario 2/2',
                     'lock 10 A calendario 0/0 NA', 'PH8-31 calendario 160/160',
                     'PH56-79 calendario 160/160', 'fase 6 calendario 160/160',
                     'cambios 12 1 4 3 4', 'Integridad COAST PASS'):
            self.assertIn(text, result)
        self.assertNotIn(source.CONTROL, result)
        files[source.B]['sessions'].pop()
        result = audit(source.B, False)
        for text in ('sesion 4 sin verificar sin iniciar', 'Total B calendario 280/320',
                     'PH80-103 calendario 140/160', 'fase 2 calendario 120/160', 'Integridad COAST FAIL'):
            self.assertIn(text, result)
        files[source.CONTROL]['sessions'][0]['coast']['err'] = 1
        with self.assertRaisesRegex(ValueError, 'control tecnico'):
            audit(source.B, False)
        with self.assertRaisesRegex(ValueError, 'coast_b'):
            temporal.report(source.A)


if __name__ == '__main__':
    unittest.main()
