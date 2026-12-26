# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas MIDPOINT de calidad con registros sinteticos y documentos en memoria."""
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

import midpoint_effect as effect
import midpoint_quality as q
import midpoint_reader_test as bank
from midpoint_reader_test import A, B, CONTROL
import midpoint_temporal as temporal
from twin_sessions_test import item


class TemporalTests(unittest.TestCase):
    """Separa saldos, concordancia por pareja y direccion de los cambios por sesion."""

    def test_plan(self):
        """Cada posicion elegible se usa una vez y las identidades quedan fuera."""
        for name in (A, B):
            for index in range(4):
                row = bank.synthetic(index, name)
                with q.host.scope():
                    q.host.validate(row, index, name)
                    s = q.quality.analyze(name, index, row)
                plan = temporal.match(s)
                self.assertEqual(len(plan.pairs), 40)
                used = {r.i for pair in plan.pairs for r in pair}
                self.assertEqual(used, {i for i in range(8, 104) if (i-8) % 12 >= 2})
                for x, y in plan.pairs:
                    self.assertEqual(y.i, x.i+48)
                    self.assertEqual(x.key, y.key)
                self.assertFalse(plan.omitted)
                with self.assertRaises(ValueError):
                    temporal.match(replace(s, readings=s.readings + s.readings[:1]))
                with self.assertRaises(ValueError):
                    temporal.match(replace(s, reason='veto'))

    def test_partial(self):
        """El plan distingue ambos lados ausentes y geometria desigual sin sustituciones."""
        row = bank.synthetic(grants=set(bank.ALL)-{8, 10, 59, 12, 60})
        with q.host.scope():
            q.host.validate(row, 0, A)
            s = q.quality.analyze(A, 0, row)
        plan = temporal.match(s)
        self.assertEqual(plan.omitted, dict(solo_final=(10,), solo_inicial=(11,), ninguna=(12,)))
        self.assertEqual(plan.coverage(), Counter(previstas=40, iniciales=38, finales=38, ambas=37,
                                                   pares=37, solo_final=1, solo_inicial=1, ninguna=1))
        r = next(r for r in s.readings if r.i == 61)
        for j in range(len(r.key)+1):
            if j == len(r.key):
                altered = replace(r, bits=r.bits+1)
            else:
                key = list(r.key)
                key[j] = 'distinto'
                altered = replace(r, key=tuple(key))
            changed = replace(s, readings=tuple(altered if a.i == r.i else a for a in s.readings))
            compared = temporal.match(changed)
            self.assertEqual(compared.omitted['incompatible'], (13,))
            self.assertEqual(compared.coverage()['ambas'], 37)
            self.assertEqual(compared.coverage()['pares'], 36)

    def test_signed_deltas(self):
        """La mediana de diferencias no se reemplaza por la diferencia de medianas."""
        pairs = ((item(10, True, False, t=6000, lower=1000), item(58, False, True, t=5000, lower=2000, r=None)),
                 (item(11, False, True, t=1000, lower=3000, r=0), item(59, True, True, t=2000, lower=2000)),
                 (item(12, True, True, t=1500, lower=2000), item(60, False, False, t=1400, lower=2500)))
        plan = temporal.Schedule(pairs, {})
        u, w = [temporal.measure(plan, arm) for arm in ('U', 'W')]
        self.assertEqual((u.net, w.net), (-1, 0))
        self.assertEqual((u.counts['perdidas'], u.counts['recuperaciones']), (2, 1))
        self.assertEqual((u.medians['T11B'], u.medians['L'], u.medians['R']), (-100, 500, Fraction(1, 2)))
        self.assertEqual(w.medians, u.medians)
        self.assertEqual(u.concordance['R'], Counter(favorable=1, empate=1, indefinido=1))
        self.assertEqual(u.defined['R'], 2)
        for k in ('T11B', 'L'):
            self.assertEqual(u.direction(k), 'favorable')
            self.assertEqual(w.direction(k), 'tasa_igual')
            self.assertEqual(u.concordance[k], Counter(favorable=3))
            self.assertEqual(w.concordance[k], Counter(favorable=1, contrario=1))
        self.assertEqual(u.direction('R'), 'contrario')

    def test_no_pairs(self):
        """Un veto conserva sus cuarenta posiciones pero no tiene saldo ni direccion."""
        with q.host.scope():
            s = q.quality.analyze(A, 0, None, 'sin iniciar')
        plan = temporal.match(s)
        self.assertEqual(plan.coverage()['sin_verificar'], 40)
        for arm in ('U', 'W'):
            change = temporal.measure(plan, arm)
            self.assertIsNone(change.net)
            self.assertTrue(all(v is None for v in change.medians.values()))
            self.assertEqual(change.direction('L'), 'indefinido')


class BenefitTests(unittest.TestCase):
    """Comprueba todos los contrastes de beneficio y la inversion completa de vecinos."""

    def test_classes(self):
        """Once y cero cero tienen igual beneficio aunque difieran en ambas decisiones."""
        rows = [item(10, False, True, t=1, lower=3, r=None), item(11, True, True, t=2, lower=2, r=2),
                item(12, False, False, t=1, lower=2, r=3), item(13, True, False, t=4, lower=1, r=4)]
        result = effect.compare(rows)
        self.assertEqual(result.classes, Counter(('igual', '01_11', '01_00', '01_10', '11_10', '00_10')))
        for field in ('C', 'T11B'):
            self.assertEqual(result.votes['total', field], Counter({1: 4, 0: 1}))
            self.assertEqual(effect.score(result.votes['total', field]), Fraction(9, 10))
        self.assertEqual(result.votes['total', 'L'], Counter({1: 5}))
        self.assertEqual(result.votes['total', 'R'], Counter({1: 2, None: 3}))
        self.assertEqual(effect.score(result.votes['total', 'R']), 1)
        self.assertIsNone(effect.score(result.votes['01_11', 'R']))
        self.assertEqual(effect.compare(rows[::-1]).votes, result.votes)

    def test_weighting(self):
        """El peso de una sesion o estrato no depende de su numero de cruces."""
        gain = item(10, False, True, t=5000)
        good = item(11, True, True, t=6000)
        bad = item(12, False, False, t=4000)
        a = effect.compare([gain, good, replace(good, i=13), replace(good, i=14), replace(good, i=15)])
        b = effect.compare([gain, bad])
        c = effect.compare([gain, good])
        votes, used, n, mean = effect.summarize([[a, b], [c], []], 'total', 'C')
        self.assertEqual((used, n, mean), (3, 2, Fraction(3, 4)))
        self.assertEqual(effect.score(votes), Fraction(5, 6))

    def test_order(self):
        """Se invierten los empates por PH sin filtrar distancias ni consultar resultados."""
        rows = [item(i, False, i % 2 == 0, t=1000 if i < 14 else 9000, lower=9000 if i < 14 else 1000)
                for i in (15, 11, 14, 13, 12)]
        for field in ('L', 'T11B'):
            for reverse, expected, omitted in ((False, ((11, 12), (13, 14)), (15,)),
                                               (True, ((15, 14), (13, 12)), (11,))):
                pairs, last = effect.order(rows, field, reverse)
                self.assertEqual(tuple((a.i, b.i) for a, b in pairs), expected)
                self.assertEqual(last, omitted)
                observed = effect.compare(rows, field, reverse)
                self.assertEqual(observed.classes, Counter({'01_00': 2}))
                self.assertEqual(observed.distances, (0, 0 if reverse else Fraction(4, 5)))
                self.assertEqual(observed.omitted, omitted)
                self.assertEqual(observed.votes['total', 'R'], Counter({0: 2}))
        same = effect.compare([item(10, False, False), item(11, True, True)], 'L')
        self.assertEqual(same.classes, Counter(igual=1))
        self.assertEqual(same.distances, ())


class ReportTests(unittest.TestCase):
    """Ejercita la admision de las dos rondas y del calendario sin crear archivos."""

    @classmethod
    def setUpClass(cls):
        cls.files = bank.documents()

    def run_report(self, args, files):
        """Captura cada informe en memoria y comprueba la restauracion del lector."""
        original = (q.reader.SERIES, q.sessions.SERIES, q.quality.host.OUTPUTS, q.reader.history)
        try:
            with bank.in_memory(files), redirect_stdout(StringIO()) as out:
                ok = q.report(args)
        finally:
            self.assertEqual(original, (q.reader.SERIES, q.sessions.SERIES, q.quality.host.OUTPUTS, q.reader.history))
        return ok, out.getvalue()

    def test_invalid(self):
        """Se rechazan rutas parciales y controles fallidos antes de abrir los bloques."""
        for args in ([], [A], [B], [B, A], [A, A], [CONTROL, A], [A, 'otra/' + B], ['twincheck.json']):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.run_report(args, self.files)
        control = deepcopy(self.files[CONTROL])
        control['sessions'].pop()
        files = self.files | {CONTROL: control}
        ok, text = self.run_report([CONTROL], files)
        self.assertFalse(ok)
        self.assertIn('Control tecnico MIDPOINT FAIL', text)
        with self.assertRaises(ValueError):
            self.run_report([A, B], files)
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                q.self_test()

    def test_control(self):
        """El control contiene clases y coberturas pero nunca asociaciones ni dictamen."""
        with patch.object(q.reader, 'evaluate', side_effect=AssertionError):
            ok, text = self.run_report([CONTROL], self.files)
        self.assertTrue(ok)
        self.assertIn('cobertura midpointcheck reinicios 2/2 comparables 160/160', text)
        self.assertIn('Control tecnico MIDPOINT PASS sin dictamen de asociacion', text)
        for key in ('temporal ', 'beneficio ', 'indicador ', 'estrato ', 'T11_L ', 'TWIN', 'vecinos por'):
            self.assertNotIn(key, text)

    def test_complete(self):
        """La misma admision alimenta todas las tablas incluidas las comparaciones de sesiones."""
        with patch.object(q.reader, 'evaluate', wraps=q.reader.evaluate) as audit:
            ok, text = self.run_report([A, B], self.files)
        audit.assert_called_once_with(Path(B))
        self.assertTrue(ok)
        for key in ('Integridad para calidad MIDPOINT PASS 8/8', 'Integridad para sesiones MIDPOINT PASS 8/8',
                    'cobertura ambos reinicios 8/8 comparables 640/640', 'identidades 128/128',
                    'U cruces completos 4/4', 'W cruces completos 4/4', 'temporal ambos pares 320/320',
                    'beneficio ambos/cruces pares 2880 B igual 1264 B distinto 1616',
                    'beneficio ambos/L_directo pares 320 B igual 120 B distinto 200',
                    'beneficio ambos/T11B_inverso pares 320', 'potencia ambos 01 fiables 120',
                    'cuantizacion ambos comparaciones E 327680', 'cobertura modo2 reinicios 4/4'):
            self.assertIn(key, text)
        for phase, rv in ((0, 0), (2, 2), (4, 3), (6, 1)):
            for order in ('UW', 'WU'):
                self.assertIn(f'cobertura ambos/{order}/F{phase}/RV{rv} reinicios 4/4 comparables 80/80', text)
        for arm in ('U', 'W'):
            self.assertIn(f'cambio ambos {arm} pares 320 aciertos iniciales finales 240 240 '
                          'ambos_aciertos 208 perdidas 32 recuperaciones 32 ambos_fallos 48 saldo 0', text)
        self.assertNotIn('midpointcheck/S', text)
        self.assertNotIn('TWIN', text)

    def test_partial(self):
        """Una ausencia, un veto tecnico y un intento sin iniciar no se convierten en fallos dobles."""
        a, b = (deepcopy(self.files[name]) for name in (A, B))
        a['sessions'][0] = bank.synthetic(grants=set(bank.ALL)-{8, 10})
        bank.old.position(a['sessions'][2], 10, 14, (9999).to_bytes(2, 'little'))
        b['sessions'].pop()
        ok, text = self.run_report([A, B], self.files | {A: a, B: b})
        self.assertFalse(ok)
        for key in ('Integridad para calidad MIDPOINT FAIL 6/8', 'cruces completos 2/4',
                    'temporal ambos pares 239/320', 'temporal midpoint_a/S3 pares 0/40',
                    'beneficio midpoint_b/S4 fiables 0/80 ausentes N/D veto sin iniciar',
                    'beneficio ambos/cruces pares 2151', 'sin_verificar 80 identidades 95/128',
                    'cobertura ambos reinicios 6/8 comparables 479/640 ausente 1 tecnico 1'):
            self.assertIn(key, text)
        self.assertNotIn('cambio midpoint_a/S3', text)
        self.assertNotIn('beneficio midpoint_a/S3/cruces', text)


if __name__ == '__main__':
    unittest.main()
