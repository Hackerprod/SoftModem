# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrastes de sesiones y vecinos con decisiones conocidas, sin dispositivos ni archivos."""
from contextlib import redirect_stdout
from dataclasses import replace
from fractions import Fraction
from io import StringIO
import unittest
from unittest.mock import patch

from gain_quality import D
from twin_quality import Reading, Session
import twin_reader_test as bank
import twin_sessions as m
from twin_wire import Observation


def item(i, u, w, *, t=8000, lower=2000, k=320, order='UW', r=1):
    """Construye un objeto de calidad local con tasas de las dos rutas independientes."""
    a, b = (u, w) if order == 'UW' else (w, u)
    x = Observation(4 if order == 'WU' else 0, *bank.SAMPLE, 1 if a else 9, 1 if b else 9, False)
    data = {name: lower if name in D else t for name in m.INDICATORS}
    data.update(R=r, L=Fraction(lower))
    return Reading(i, (0, 0, 1, 2, k, 1, 0, order), data, 512, x)


def sample(rows, inv=0):
    """El banco aritmetico usa grupos pequenos, separados del plan de 80 lecturas."""
    return Session('twin_a/S3' if inv else 'twin_a/S1', 2, inv, None, (), tuple(rows), (), {})


class ContrastTests(unittest.TestCase):
    """Las tasas, las medianas y la direccion se calculan de forma independiente."""

    def test_coverage_reversal(self):
        """La diferencia en asignaciones puede invertir la direccion de la tasa."""
        a = sample([item(10, True, False, t=7000, lower=3000), item(11, True, True, t=7001)])
        b = sample([item(10+i, i < 3, i < 2) for i in range(4)], inv=1)
        x = m.contrast(a, b, 'U')
        self.assertEqual(x.rates, dict(fiables=Fraction(-1, 4), previstas=Fraction(1, 80),
                                       comunes=Fraction(-1, 4)))
        self.assertEqual(x.raw['T11B'], Fraction(1999, 2))
        self.assertEqual(x.raw['L'], -500)
        self.assertEqual(x.votes('fiables')['L'], 'contrario')
        self.assertEqual(x.votes('previstas')['L'], 'favorable')
        self.assertEqual(x.votes('previstas')['R'], 'empate')
        self.assertEqual(m.changed(x.rates['fiables'], x.rates['previstas']), 'inversion')
        y = m.contrast(a, b, 'W')
        self.assertEqual(y.rates['fiables'], 0)
        self.assertTrue(all(z == 'tasa_igual' for z in y.votes('fiables').values()))
        self.assertEqual(m.changed(0, y.rates['previstas']), 'cambio_de_empate')
        self.assertEqual(m.changed(0, 0), 'igual')
        self.assertEqual(m.changed(0, None), 'indefinido')

    def test_shared_keys(self):
        """Los cambios de K y orden separan estratos. Los tamanos no fijan el peso."""
        a = sample([item(10, False, True, t=1200), item(11, True, True, t=3000, k=512),
                    item(12, True, False, t=8000, k=512, order='WU')])
        b = sample([item(10+i, True, False, t=2000) for i in range(5)] +
                   [item(15, False, False, k=512, t=4900, r=None)], 1)
        x = m.contrast(a, b, 'U')
        self.assertEqual(x.sizes, (3, 2, 2))
        self.assertEqual(x.rates['fiables'], Fraction(1, 6))
        self.assertEqual(x.rates['comunes'], 0)
        self.assertEqual(x.shared['T11B'], Fraction(800+1900, 2))
        self.assertEqual(x.missing['R'], 1)
        self.assertIsNone(x.shared['R'])
        self.assertEqual(x.votes('comunes')['R'], 'indefinido')
        self.assertEqual(x.votes('comunes')['C'], 'tasa_igual')
        self.assertEqual(x.raw['R'], 0)
        with self.assertRaises(ValueError):
            m.contrast(a, replace(b, reason='veto'), 'U')
        with self.assertRaises(ValueError):
            m.contrast(a, replace(b, mode=3), 'U')
        for name in ('twin_b/S3', 'twincheck/S1', 'twin_a/S4'):
            with self.assertRaises(ValueError):
                m.contrast(a, replace(b, name=name), 'U')

    def test_undefined(self):
        """Sin estratos compartidos no hay estimacion ni empate en ese contraste."""
        a = sample([item(10, False, True, r=None)])
        b = sample([item(10, True, False, order='WU', r=None)], 1)
        x = m.contrast(a, b, 'W')
        self.assertIsNone(x.rates['comunes'])
        self.assertIsNone(x.raw['R'])
        self.assertTrue(all(v is None for v in x.shared.values()))
        self.assertTrue(all(v == 'indefinido' for v in x.votes('comunes').values()))
        self.assertIsNone(m.rate([], 'U'))
        self.assertEqual(m.vote('P11B', -1, -1), 'favorable')
        self.assertEqual(m.vote('D11B', -1, -1), 'contrario')
        self.assertEqual(m.vote('L', -1, 1), 'favorable')

    def test_repeated_or_identity(self):
        """Una fila de identidad o dos copias de la misma PH invalidan la agrupacion."""
        r = item(10, True, True)
        duplicate = replace(r, key=(*r.key[:-1], 'WU'))
        identity = replace(r, observation=r.observation._replace(flags=32768))
        for rows in ((r, duplicate), (identity,)):
            with self.assertRaises(ValueError):
                m.strata(rows)


class NeighborTests(unittest.TestCase):
    """El orden y las exclusiones de extremos nunca se basan en los resultados."""

    def test_tie_breaking(self):
        """La inversion revierte todos los empates incluido el extremo impar."""
        rows = [item(i, i % 2, True) for i in (16, 10, 12, 15, 11)]
        for field in m.MATCH:
            for reverse, expected, last in ((False, ((10, 11), (12, 15)), 16),
                                            (True, ((16, 15), (12, 11)), 10)):
                pairs, omitted = m.pairs(rows, field, reverse)
                self.assertEqual(tuple((a.i, b.i) for a, b in pairs), expected)
                self.assertEqual(omitted, last)
                self.assertEqual(len({r.i for pair in pairs for r in pair}), 4)
                x = m.neighbors(sample(rows), 'U', field, reverse)
                self.assertEqual(x.omitted, (last,))
                self.assertEqual(x.counts['empate'], 2)
                self.assertEqual(x.score, Fraction(1, 2))
                self.assertEqual(x.distances, (0, 0))
                y = m.neighbors(sample(rows), 'W', field, reverse)
                self.assertEqual(y.counts['ambos'], 2)
                self.assertIsNone(y.score)

    def test_direction(self):
        """Califica L menor y T11 mayor. La distancia usa el indicador de emparejamiento."""
        rows = [item(10, True, False, t=6000, lower=2000),
                item(11, False, True, t=5000, lower=3000),
                item(12, False, False, t=4000, lower=4000)]
        for field in m.MATCH:
            x = m.neighbors(sample(rows), 'U', field, False)
            self.assertEqual(x.score, 1)
            self.assertEqual(x.distances, (Fraction(1, 10),))
            self.assertEqual(x.omitted, (12,))
            y = m.neighbors(sample(rows), 'W', field, False)
            self.assertEqual(y.score, 0)
            self.assertEqual(y.counts['contrario'], 1)
            z = m.neighbors(sample(rows), 'U', field, True)
            self.assertEqual(z.omitted, (10,))
            self.assertEqual(z.counts['ninguno'], 1)
            self.assertIsNone(z.score)

    def test_equal_weights(self):
        """Dos estratos de distinto tamano y dos sesiones distinguen los tres promedios."""
        first = [item(10, True, True, t=9000, lower=1000),
                 item(11, False, False, t=8000, lower=2000),
                 item(12, True, True, t=7000, lower=1000),
                 item(13, False, False, t=5000, lower=2000),
                 item(14, False, False, t=5000, lower=1000, k=512),
                 item(15, True, True, t=1000, lower=2000, k=512)]
        second = first[:2]
        x, y, z = [m.neighbors(sample(rows), 'U', 'T11B', False)
                   for rows in (first, second, first[:1])]
        self.assertEqual(x.score, Fraction(1, 2))
        self.assertEqual(y.score, 1)
        self.assertIsNone(z.score)
        c, points, n, score, typical, maximum = m.neighbor_summary([x, y, z])
        self.assertEqual((points, n, score), (3, 4, Fraction(3, 4)))
        self.assertEqual((typical, maximum), (Fraction(3, 20), Fraction(2, 5)))
        self.assertEqual((c['mayor'], c['igual'], c['menor'], c['reinicios']), (1, 1, 0, 2))
        self.assertEqual(m.neighbor_summary([z])[1:], (0, 0, None, None, None))
        x = m.neighbors(sample(first[:4]), 'U', 'T11B', False)
        y = m.neighbors(sample(first[4:]), 'U', 'T11B', False)
        _, points, n, score, _, _ = m.neighbor_summary([x, y])
        self.assertEqual((points/n, score), (Fraction(2, 3), Fraction(1, 2)))


class ReportTests(unittest.TestCase):
    """Reproduce todo el camino de admision sobre los documentos sinteticos del lector."""

    def report(self, files):
        """Conserva el texto y el codigo tecnico por separado."""
        with bank.in_memory(files), redirect_stdout(StringIO()) as stream:
            ok = m.report(bank.B)
        self.text = stream.getvalue()
        return ok

    def test_report_and_veto(self):
        """Los vetos se comunican aunque aun haya cruces descriptivos completos."""
        files = bank.documents()
        self.assertTrue(self.report(files))
        for text in ('Integridad para sesiones TWIN PASS 8/8', 'Control tecnico previo excluido',
                     'U cruces completos 4/4', 'W cruces completos 4/4', 'medianas',
                     'twin_a/S1 modo 2 inv 0 fiables 80/80', 'comparables 8/8'):
            self.assertIn(text, self.text)
        self.assertNotIn('twincheck/S', self.text)
        self.assertEqual(self.text.count('distancia mediana maxima'), 8)
        files[bank.A]['sessions'][0]['probe'][0]['alt'] = 250000
        files[bank.B]['sessions'].pop()
        self.assertFalse(self.report(files))
        for text in ('Integridad para sesiones TWIN FAIL 6/8', 'cruces completos 2/4',
                     'twin_b/S4 veto sin iniciar', 'cruce omitido', 'veto PROBE', 'sin evaluar'):
            self.assertIn(text, self.text)
        for name in (bank.A, bank.CONTROL):
            with self.assertRaises(ValueError):
                m.report(name)

    def test_empty_suite(self):
        """Ni siquiera en modo optimizado se admite una autoprueba vacia."""
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                m.self_test()


if __name__ == '__main__':
    unittest.main()
