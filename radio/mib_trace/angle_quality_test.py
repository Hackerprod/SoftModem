# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de aritmetica y clasificacion en memoria sin generar registros de placa."""
from collections import Counter
from contextlib import redirect_stdout
from fractions import Fraction as F
from io import StringIO
from itertools import product
from math import atan2, pi
import unittest
from unittest.mock import patch

import angle_host as host
import angle_quality as q


def point(ok, p, t, d):
    """Punto de calculo sin trama ni transporte para comprobar ordenes y empates."""
    m = dict.fromkeys(q.FIELDS, 0)
    m.update(P11B=p, T11B=t, D11B=d, Z=F(1, 4))
    return q.Reading(ok, m, ((0, 0),)*6, 1, 4, 0)


class Ranking(unittest.TestCase):
    """Oraculos separados de la implementacion de conteos agrupados."""

    def test_midranks(self):
        """Comprueba la concordancia por suma de rangos medios sin formar cruces en el oraculo."""
        for column in product((-1, 0, 1), repeat=5):
            ordered = sorted(column)
            ranks = [F(2*ordered.index(v) + ordered.count(v) + 1, 2) for v in column[:2]]
            expected = (sum(ranks) - 3) / 6
            readings = [point(i < 2, v, v+1, v+1) for i, v in enumerate(column)]
            groups = {(0,): ([0, 1], [2, 3, 4])}
            value = q.compare(groups, readings)[0].value
            self.assertEqual(value, q.Score(expected, expected, 1-expected))

    def test_cartesian(self):
        """Compara puntos directos con los cruces agrupados para los 27 signos."""
        reference = dict(P11B=0, T11B=8, D11B=2)
        scores = [F(), F(), F()]
        n, counts = 0, Counter()
        for weight, (p, t, d) in enumerate(product(range(-1, 2), range(7, 10), range(1, 4)), 1):
            current = dict(P11B=p, T11B=t, D11B=d)
            counts[q.signs(current, reference)] += weight
            n += weight
            for j, (a, b) in enumerate(((p, 0), (t, 8), (2, d))):
                scores[j] += weight*(F(1, 2) if a == b else int(a > b))
        self.assertEqual(len(counts), 27)
        self.assertEqual(n, counts.total())
        self.assertEqual(q.score(counts), q.Score(*(s/n for s in scores)))
        self.assertIsNone(q.score(Counter()))
        with redirect_stdout(StringIO()) as output:
            q.show_crosses('prueba', Counter(dict.fromkeys(counts, 1)))
        text = output.getvalue()
        self.assertIn('todos 27 corrige_invierte 3 3 T_empata_P_favor_empate_contra 3 3 3', text)
        self.assertIn('opuestos_T_D 6 corrige_invierte 1 1 T_empata_P_favor_empate_contra 0 0 0', text)

    def test_levels(self):
        """Dos estratos desiguales tienen pesos iguales y dos puros quedan fuera."""
        readings = [point(True, 0, 4, 3), point(False, -1, 5, 5), point(False, 0, 4, 3),
                    point(True, -2, 5, 6), point(False, 1, 4, 5)]
        groups = {1: ([0], [1, 2]), 2: ([3], [4]), 3: ([0], []), 4: ([], [1])}
        strata = q.compare(groups, readings)
        self.assertEqual([s.crosses.total() for s in strata], [2, 1, 0, 0])
        session = q.Session(2, (), strata)
        self.assertEqual(session.value, q.Score(F(3, 8), F(5, 8), F(3, 8)))
        self.assertEqual(session.value.delta, F(-1, 4))
        self.assertIsNone(q.Session(2, (), strata[2:]).value)
        self.assertEqual(q.mean_score([session.value, strata[0].value]).delta, F(1, 8))
        with self.assertRaises(ValueError):
            q.compare({1: ([1], [0])}, readings)

    def test_decision(self):
        """Un modo empatado veta un bloque positivo y un reinicio ausente deja N/D."""
        order = (2, 3, 2, 3)
        one, zero, tiny = F(1), F(0), F(1, 10**50)
        full = [tiny]*4
        cases = (([one, one, zero, one], 'PASS'), ([tiny, tiny, tiny, tiny], 'PASS'),
                 ([one, one, -one+tiny, one], 'PASS'), ([one, one, -one, one], 'FAIL'),
                 ([one, tiny, one, -tiny], 'FAIL'), ([one, one, zero, zero], 'FAIL'),
                 ([zero]*4, 'FAIL'), ([one, one, one, None], q.MISSING), ([one]*3, q.MISSING))
        for values, status in cases:
            self.assertEqual(q.repetition([values, full], order), status)
            self.assertEqual(q.repetition([full, values], order), status)
        self.assertEqual(q.repetition([[zero]*4, [None]*4], order), q.MISSING)
        for blocks in ([full], [full, [1.0]*4]):
            with self.assertRaises(ValueError):
                q.repetition(blocks, order)

    def test_dimensions(self):
        """Cada una de las siete claves separa estratos sin usar las segundas."""
        key = (0, 0, 3, 4, 160, 2, 0)
        keys = [key, key] + [(*key[:i], key[i]+1, *key[i+1:]) for i in range(len(key))]
        fields = {k: {} for k in ('ph', 'qual', 'span', 'join')}
        for n, (phase, rv, rb, nr, k, cfi, parity) in enumerate(keys):
            i = q.CALIBRATION + 2*n
            fields['ph'][i] = dict(phase=phase, rv=rv)
            fields['qual'][i] = dict(rb=rb, nr=nr, k=k, cfi=cfi)
            fields['span'][i] = dict(b=1, parity=parity)
            fields['join'][i] = dict(trust=1, accepted=int(n == 0), used=0)
        with patch.object(q, 'SLOTS', i+2):
            groups = q.first_strata(fields)
            self.assertEqual(len(groups), 8)
            self.assertEqual(groups[key], ([8], [10]))
            self.assertEqual(sum(len(a)*len(b) for a, b in groups.values()), 1)
            fields['join'][10]['trust'] = 0
            self.assertEqual(q.first_strata(fields)[key], ([8], []))
            fields['join'][10]['used'] = 1
            with self.assertRaises(ValueError):
                q.first_strata(fields)


class Descriptive(unittest.TestCase):
    """Pruebas de orientacion, magnitudes y exclusiones."""

    def test_direction(self):
        """El corte entre pi y menos pi no crea un giro de una vuelta completa."""
        self.assertEqual(q.circular([(0, 0)]), (0, None, None))
        self.assertEqual(q.circular([(0, 0), (1, 0)]), (1, 0, 0))
        self.assertIsNone(q.circular([(1, 0), (-2, 0)])[2])
        a, b = (-100, 1), (-100, -1)
        self.assertAlmostEqual(abs(q.circular([a, b])[2]), pi*1000)
        self.assertAlmostEqual(q.circular([q.change(a, b)])[2], 2000*atan2(1, 100))
        self.assertAlmostEqual(q.circular([q.change(b, a)])[2], -2000*atan2(1, 100))
        self.assertEqual(q.circular([q.change((0, 0), b)]), (0, None, None))
        self.assertAlmostEqual(q.circular([(0, -1), (10, 0)])[2], -250*pi)

    def test_columns(self):
        """Verifica origen A y B, orden de las zonas y ceros antes de sumar."""
        fields = dict(ph=[dict(grant=1)], join=[dict(trust=1, accepted=0, used=0)],
                      qual=[dict(n0=120, n1=240, angle=-12, t01=1, d0=7, d1=9, f01=15, f23=16)],
                      smt=[dict(zero=12, t01=2, d0=8, d1=10)],
                      span=[dict(b=1, t23a=3, t23b=4, t11a=5, t11b=6, d11a=11, d11b=12)])
        vectors = tuple((i, 0) for i in (1, -2, 3, -4, 5, -6))
        x = q.measure(fields, 0, vectors)
        self.assertEqual(tuple(x.metrics.values()), (1, -2, 3, -4, 5, -6, *range(1, 13), 15, 16, 12, F(1, 30)))
        self.assertEqual((x.turn, x.zero, x.bits), (-12, 12, 360))
        for missing in (None, vectors[:-1]):
            with self.assertRaises(ValueError):
                q.measure(fields, 0, missing)
        fields['join'][0]['trust'] = fields['ph'][0]['grant'] = 0
        self.assertIsNone(q.measure(fields, 0, None))
        with self.assertRaises(ValueError):
            q.measure(fields, 0, vectors)
        fields['join'][0]['accepted'] = 1
        with self.assertRaises(ValueError):
            q.measure(fields, 0, None)

    def test_changes(self):
        """Todos los patrones de signo y empate conservan ambas particiones."""
        for delta in product((-1, 0, 1), repeat=6):
            values = dict.fromkeys((*q.T, *q.D), 0)
            values.update(dict(zip((*q.PILOTS, *q.SPREAD), delta, strict=True)))
            t, d = delta[:3], delta[3:]
            expected = ('empate' if 0 in d else sum(x > 0 for x in d),
                        'empate' if 0 in t else 'suben' if t == (1,)*3 else 'resto')
            self.assertEqual(q.changes(values), expected)

    def test_coverage(self):
        """La segunda sola y la suma rescatan parejas sin cambiar la primera."""
        a, b = point(True, 1, 2, 1), point(False, -1, 3, 4)
        pairs = [q.Pair(0, 0, None, a, False), q.Pair(1, 0, b, a, True),
                 q.Pair(2, 1, a, None, False), q.Pair(3, 1, None, None, False)]
        self.assertEqual(q.counts(pairs), (4, 2, 1, 3))
        with redirect_stdout(StringIO()) as output:
            q.describe('control', [q.Session(2, pairs, ())], 2, technical=True)
        text = output.getvalue()
        self.assertNotIn('principal', text)
        self.assertIn('parejas_sin_verificar 48', text)
        self.assertIn('ausentes1 2 ausentes2 2 ambas_ausentes 1', text)
        self.assertIn('todas 4/8 ceros/E 4/16', text)
        self.assertIn('suma aciertos_fallos 1 0', text)

    def test_no_crossover(self):
        """Los contrastes secundarios no completan un estrato puro del principal."""
        a, b = point(True, 1, 2, 1), point(False, -1, 3, 4)
        key = (0, 0, 3, 4, 160, 2)
        strata = q.compare({(*key, 0): ([0], []), (*key, 1): ([], [1])}, [a, b])
        pairs = (q.Pair(0, 0, a, None, False), q.Pair(1, 1, b, None, False))
        session = q.Session(2, pairs, strata)
        with patch.object(q, 'PAIRS', 2), redirect_stdout(StringIO()) as output:
            q.detail('prueba', session)
        text = output.getvalue()
        self.assertIn('sin_contraste prueba sin_estrato_mixto', text)
        self.assertIn('principal prueba reinicios 0/1 mixtos 0/2', text)
        self.assertIn('sin_contraparte 1 1 cruces 0', text)
        self.assertIn('historico_sin_estratos prueba aciertos_fallos 1 1 reinicios_mixtos 1/1 cruces 1', text)
        self.assertIn('media_disponible prueba N/D completa N/D', text)
        self.assertIn('paridad_delta prueba D11B 3', text)

    def test_session_boundaries(self):
        """Una sesion sin datos medibles no toma prestadas lecturas de otra celda."""
        a, b = point(True, 1, 2, 1), point(False, -1, 3, 4)
        perfect = q.Session(2, (q.Pair(0, 0, a, None, False),), ())
        lost = q.Session(2, (q.Pair(0, 0, b, None, False),), ())
        empty = q.Session(2, (q.Pair(0, 0, None, None, False),), ())
        with patch.object(q, 'PAIRS', 1), redirect_stdout(StringIO()) as output:
            q.whole_sessions('separadas', [(perfect,), (lost,)])
            q.whole_sessions('mixtas', [(perfect, lost), (perfect, empty)])
            with self.assertRaises(ValueError):
                q.whole_sessions('error', [(perfect, q.Session(3, lost.pairs, ()))])
        text = output.getvalue()
        self.assertIn('cruces_medibles 0/0 sin_contraste', text)
        self.assertIn('sin_primeras_fiables 0 1 cruces_medibles 1/2', text)
        self.assertIn('sesiones_indicador mixtas D11B 1 4 cruces 1/0/0', text)

    def test_missing_resets(self):
        """Los archivos vacios conservan los ocho reinicios previstos y ningun voto."""
        def rejected(path):
            """Unicamente reproduce el estado del lector cuando faltan todos los reinicios."""
            order = host.OUTPUTS[path.name]
            return dict(order=order, sessions=[], sha256=''), dict.fromkeys(range(len(order)), 'sin iniciar')

        with patch('angle_metrics.read_series', side_effect=rejected), redirect_stdout(StringIO()) as output:
            self.assertFalse(q.report(host.SERIES))
        text = output.getvalue()
        self.assertIn('principal ambos reinicios 0/8', text)
        self.assertIn('parejas_sin_verificar 384', text)
        self.assertIn('Repetibilidad principal de P11B frente a T11B N/D', text)
        self.assertNotIn('sin_contraste angle_a/S', text)

    def test_rejected_paths(self):
        """El control aislado nunca se puede combinar con la serie principal."""
        a, b = host.SERIES
        for args in ([a], [b], [a, a], [b, a], [host.CONTROL, a], [a, 'otro/' + b]):
            with self.assertRaises(ValueError):
                q.report(args)


if __name__ == '__main__':
    unittest.main()
