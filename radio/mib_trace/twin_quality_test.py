# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba los contrastes TWIN con casos calculables a mano y paquetes en memoria."""
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from io import StringIO
from pathlib import Path
from types import ModuleType
import unittest
from unittest.mock import patch

from gain_quality import medians, quantization
import twin_quality as q
from twin_host import CONTROL, SERIES
import twin_wire as wire

# El generador heredado solo utiliza un flujo de bytes en memoria.
with patch.dict('sys.modules', serial=ModuleType('serial')):
    import twin_reader_test as bank


KEY = (0, 0, 1, 2, 80, 2, 0, 'UW')
A, B = SERIES


def reading(i, state, strength=2, key=KEY, **values):
    """Mayor fuerza implica mejores pilotos y menor dispersion en este banco artificial."""
    a, b = [1 if bit == '1' else 9 for bit in state]
    flags = wire.PRESENT | wire.DEFINED
    if key[-1] == 'WU':
        flags |= wire.APPLIED | wire.PLAN
        a, b = b, a
    x = wire.Observation(flags, 2, 3, 5, 1, 4, 8000, -333, 1.25, 2., .5, a, b, False)
    common = dict.fromkeys(('R', 'C', 'Pfin/Pini', 'T01B', 'T23B', 'T11B', 'P11B'), strength)
    common.update(dict.fromkeys(('D0B', 'D1B', 'D11B', 'L'), 10-strength))
    return q.Reading(i, key, common | values, 512, x)


class StrataTests(unittest.TestCase):
    """Los resultados son exactos e independientes de la representacion impresa."""

    def test_orientation(self):
        """U y W se separan del orden fisico. En 01 contra 10 se invierte cada signo."""
        for order in ('UW', 'WU'):
            key = (*KEY[:-1], order)
            rows = [reading(10, '01', 1, key), reading(12, '10', 2, key)]
            for target, expected in (('U', 1), ('W', 0), (q.EXCLUSIVE, 1)):
                group = q.stratify(rows, target)
                self.assertEqual(group[0].left, (12,) if target == 'U' else (10,))
                for field in q.FIELDS:
                    with self.subTest(order=order, target=target, field=field):
                        if field == 'Pfin/Pini':
                            self.assertIsNone(q.score(group, field))
                            counts = group[0].crosses[field]
                            self.assertEqual(counts.wins, int(target == 'U'))
                            self.assertEqual(counts.losses, int(target != 'U'))
                        else:
                            self.assertEqual(q.score(group, field), expected)

    def test_classes(self):
        """Las clases comunes se incluyen en cada brazo y nunca en 01 frente a 10."""
        rows = [reading(i, code) for i, code in enumerate(('00', '01', '10', '11'), 10)]
        for target, left, right in (('U', (12, 13), (10, 11)), ('W', (11, 13), (10, 12)),
                                    (q.EXCLUSIVE, (11,), (12,))):
            group = q.stratify(rows, target)
            self.assertEqual((group[0].left, group[0].right), (left, right))
            self.assertEqual(group[0].crosses['L'].ties, len(left)*len(right))
            self.assertEqual(q.score(group, 'L'), Fraction(1, 2))
        pure = q.stratify([rows[0], rows[3]], q.EXCLUSIVE)
        self.assertIsNone(q.score(pure, 'C'))
        self.assertEqual(pure[0].size, 0)
        with self.assertRaises(ValueError):
            q.stratify(rows, 'desconocido')

    def test_coordinates(self):
        """Un cambio en una sola coordenada basta para impedir el cruce."""
        for i, value in enumerate((4, 3, 2, 3, 88, 3, 1, 'WU')):
            key = KEY[:i] + (value,) + KEY[i+1:]
            rows = [reading(10, '01'), reading(14, '10', key=key)]
            for target in q.TARGETS:
                with self.subTest(i=i, target=target):
                    group = q.stratify(rows, target)
                    self.assertEqual(len(group), 2)
                    self.assertIsNone(q.score(group, 'L'))

    def test_missing(self):
        """R ausente no genera un empate ni afecta las otras magnitudes o clases."""
        rows = [reading(10, '10', R=0), reading(14, '01', R=1),
                reading(18, '00', R=None, key=(*KEY[:-1], 'WU'))]
        self.assertEqual(medians(rows)['R'], Fraction(1, 2))
        self.assertIsNone(q.score(q.stratify(rows, 'U'), 'R'))
        self.assertEqual(q.score(q.stratify(rows, 'W'), 'C'), Fraction(1, 2))
        self.assertEqual(q.score(q.stratify(rows, q.EXCLUSIVE), 'R'), 0)
        group = q.stratify(rows + [reading(22, '01', R=None)], q.EXCLUSIVE)
        self.assertEqual(group[0].missing_r, (22,))
        self.assertEqual(group[0].crosses['R'], q.Crosses(0, 0, 1))
        self.assertIsNone(q.score(group, 'R'))

    def test_joint(self):
        """Se clasifican empates de cualquiera de los dos indicadores antes de comparar."""
        miss = reading(14, '00', T11B=5, L=5)
        for t, lower, label in ((6, 4, 'ambos'), (4, 4, 'solo_L'), (6, 6, 'solo_T11'),
                                (4, 6, 'ninguno'), (5, 4, 'empate'), (6, 5, 'empate'), (5, 5, 'empate')):
            hit = reading(10, '10', T11B=t, L=lower)
            self.assertEqual(q.pilot_dispersion(hit, miss), label)
        tied = q.stratify([reading(10, '10', T11B=5), miss], 'U')
        self.assertIsNone(q.agreement([tied])[2])
        self.assertIsNone(q.agreement([()])[2])

    def test_weight(self):
        """Dos estratos de diferente tamano y dos sesiones no se ponderan por sus cruces."""
        other = (*KEY[:-1], 'WU')
        rows = [reading(10, '10', T11B=1, L=1), reading(12, '00', T11B=2, L=2),
                reading(16, '10', key=other, T11B=2, L=2)]
        rows.extend(reading(i, '00', key=other, T11B=1, L=1) for i in (20, 24, 28))
        first = q.stratify(rows, 'U')
        second = q.stratify(rows[:2], 'U')
        self.assertEqual(q.score(first, 'L'), Fraction(1, 2))
        self.assertEqual(q.score(second, 'L'), 1)
        counts, shares, fraction = q.agreement([first, second, ()])
        self.assertEqual(counts, Counter(solo_L=2, solo_T11=3))
        self.assertEqual(shares, [(Fraction(1, 2), Fraction(1, 2)), (1, 0)])
        self.assertEqual(fraction, Fraction(3, 4))
        a = q.Session('A', 2, 0, None, (), (), (), {'U': first})
        b = replace(a, name='B', strata={'U': second})
        with redirect_stdout(StringIO()) as output:
            q.contrast('grupo', (a, b), None, 'U')
        self.assertIn('indicador grupo/U L cruces 5/5 2/0/3 reinicios 2/2 '
                      'media_disponible 0.75 exacta 3/4', output.getvalue())


class DataTests(unittest.TestCase):
    """Usa el transporte sintetico con dos rondas y los mismos lectores del diagnostico."""

    def test_measure(self):
        """Usa el estimador B, las longitudes reales de cada mitad y la proyeccion con signo."""
        row = bank.synthetic(grants=set(bank.ALL)-{8, 10}, same={11})
        q.host.validate(row, 0, A)
        original = deepcopy(row)
        session = q.analyze(A, 0, row)
        self.assertEqual(row, original)
        self.assertEqual((len(session.positions), len(session.readings), len(session.controls)), (96, 79, 15))
        item = session.readings[0]
        self.assertEqual((item.i, item.bits, item.key), (11, 512, (4, 3, 1, 2, 80, 2, 0, 'UW')))
        self.assertTrue(item.observation.same_input)
        self.assertFalse(item.observation.identity)
        self.assertEqual(item.values, {'R': Fraction(1, 2), 'C': 8000, 'Pfin/Pini': Fraction(8, 5),
                                      'T01B': 353, 'T23B': 454, 'T11B': 555, 'P11B': -333,
                                      'D0B': 51, 'D1B': 152, 'D11B': 556, 'L': Fraction(1725, 16)})
        self.assertEqual(session.readings[1].observation.outcome, '10')
        self.assertEqual(session.readings[1].key[-1], 'WU')
        with self.assertRaises(ValueError):
            q.stratify(session.controls, 'U')
        with self.assertRaises(ValueError):
            q.analyze(B, 0, row)

    def test_flags(self):
        """Una cola puede contener varios sucesos en la misma lectura. Se distingue R cero."""
        row = bank.synthetic()
        bank.position(row, 10, 24, bytes(4))
        bank.position(row, 11, 24, bytes(4))
        bank.flip(row, 1, 8, 16 | 32 | 64 | 128)
        bank.flip(row, 1, 9, 1)
        q.host.validate(row, 0, A)
        session = q.analyze(A, 0, row)
        a, b = session.readings[:2]
        self.assertIsNone(a.values['R'])
        self.assertEqual(b.values['R'], 0)
        self.assertEqual(medians((a, b))['R'], 0)
        totals = quantization((a, b))
        self.assertEqual(totals, Counter(E=1024, zero_u=4, zero_w=10, new=8, recovered=2, clip_u=6,
                                        clip_w=2, clipped_u=2, clipped_w=2, both=2, tail_u=1,
                                        tail_w=1, tail_both=1, tail_new=1, null=1, undefined=1))
        self.assertIsNone(q.score(session.strata['U'], 'R'))
        self.assertEqual(q.score(session.strata['U'], 'L'), Fraction(1, 2))

    def test_all_accepted(self):
        """Sin fallos el contraste no se sustituye por cero."""
        row = bank.synthetic(accepted=bank.ALL, second=bank.ALL)
        q.host.validate(row, 0, A)
        session = q.analyze(A, 0, row)
        for target in q.TARGETS:
            self.assertIsNone(q.score(session.strata[target], 'T11B'))
            self.assertEqual(sum(s.size for s in session.strata[target]), 0)

    def test_veto(self):
        """Un veto invalida la sesion completa aunque queden numerosas mediciones legibles."""
        row = bank.synthetic(grants=set(bank.ALL)-{8, 15})
        bank.position(row, 10, 14, (9999).to_bytes(2, 'little'))
        bank.change(row, 11, 9, 8)
        with self.assertRaises(ValueError):
            q.host.validate(row, 0, A)
        session = q.analyze(A, 0, row, 'veto sintetico')
        self.assertEqual((session.readings, session.controls), ((), ()))
        self.assertEqual(session.positions[0].status, 'ausente')
        self.assertEqual(session.positions[2].status, 'tecnico')
        self.assertEqual(session.positions[3].status, 'veto')
        self.assertEqual(session.positions[7].status, 'ausente')
        self.assertIn('excluida', [x.status for x in session.positions])
        self.assertTrue(all(x.value is None for x in session.positions))

    def test_terse_exclusion(self):
        """Un reinicio incompleto sin transporte solo conserva el plan y su motivo."""
        session = q.analyze(B, 3, None, 'sin iniciar')
        self.assertEqual((session.name, session.mode, session.inv), ('twin_b/S4', 3, 0))
        self.assertEqual(Counter(x.status for x in session.positions), {'sin_verificar': 96})
        self.assertEqual(sum(x.identity for x in session.positions), 16)


class IntegrationTests(unittest.TestCase):
    """Ejercita rutas, historial, vetos e informes sin ficheros fisicos ni placa."""

    @classmethod
    def setUpClass(cls):
        cls.files = bank.documents()

    def test_paths(self):
        """No se aceptan bloques sueltos, invertidos ni en carpetas distintas."""
        for args in ([], [A], [B], [B, A], [A, A], [CONTROL, A], [A, 'otra/' + B]):
            with self.subTest(args=args), self.assertRaises(ValueError):
                q.report(args)

    def test_control(self):
        """El control no usa evaluate, no tiene cruces y no emite un dictamen."""
        with bank.in_memory(self.files), redirect_stdout(StringIO()) as output, \
                patch.object(q.reader, 'evaluate', side_effect=AssertionError):
            self.assertTrue(q.report([CONTROL]))
        text = output.getvalue()
        self.assertIn('Control tecnico TWIN PASS sin dictamen de asociacion', text)
        self.assertIn('cobertura twincheck reinicios 2/2 comparables 160/160', text)
        for token in ('indicador ', 'estrato ', 'contraste twincheck', 'T11_L ', 'cruces_dependientes'):
            self.assertNotIn(token, text)
        control = deepcopy(self.files[CONTROL])
        control['sessions'].pop()
        with bank.in_memory(self.files | {CONTROL: control}), redirect_stdout(StringIO()) as output:
            self.assertFalse(q.report([CONTROL]))
        self.assertIn('Control tecnico TWIN FAIL', output.getvalue())

    def test_both(self):
        """El historial y los dos bloques se comprueban juntos antes de calcular."""
        with bank.in_memory(self.files), redirect_stdout(StringIO()) as output, \
                patch.object(q.reader, 'evaluate', wraps=q.reader.evaluate) as audit:
            self.assertTrue(q.report(SERIES))
        audit.assert_called_once_with(Path(B))
        text = output.getvalue()
        self.assertIn('Integridad para calidad TWIN PASS 8/8', text)
        self.assertIn('cobertura ambos reinicios 8/8 comparables 640/640', text)
        self.assertIn('identidades 128/128', text)
        self.assertIn('cuantizacion ambos comparaciones E 327680 ceros_U_W_nuevos_recuperados '
                      '1280 3200 2560 640 recortes_U_W 1920 640', text)
        for route, count in (('11', 360), ('10', 120), ('01', 120), ('00', 40),
                             ('U_acierto', 480), ('W_fallo', 160), ('identidad_W', 64)):
            self.assertIn(f'calidad ambos {route} fiables {count} ', text)
        for target, count in (('U', 1136), ('W', 1136), ('01_vs_10', 208)):
            self.assertIn(f'indicador ambos/{target} R cruces {count}/{count} 0/{count}/0 '
                          'reinicios 8/8 media_disponible 0.5 exacta 1/2', text)
        for phase, count in ((0, 316), (2, 316), (4, 252), (6, 252)):
            self.assertIn(f'cobertura ambos/F{phase} reinicios 4/4 comparables 160/160', text)
            for method in ('U', 'W'):
                self.assertIn(f'T11_L ambos/F{phase}/{method} cruces {count} ambos 0 solo_L 0 solo_T11 0 '
                              f'ninguno 0 empate {count} fraccion_L_desacuerdos N/D', text)
        self.assertNotIn('indicador ambos/U Pfin/Pini', text)

    def test_partial(self):
        """Los reinicios vetados no aportan votos. Las ausencias admitidas no son fallos."""
        a, b = (deepcopy(self.files[name]) for name in SERIES)
        a['sessions'][0] = bank.synthetic(grants=set(bank.ALL)-{8, 10})
        bank.position(a['sessions'][2], 10, 14, (9999).to_bytes(2, 'little'))
        b['sessions'].pop()
        with bank.in_memory(self.files | {A: a, B: b}), redirect_stdout(StringIO()) as output:
            self.assertFalse(q.report(SERIES))
        text = output.getvalue()
        self.assertIn('PH twin_a/S1 id_ausente [8]', text)
        self.assertIn('PH twin_a/S1 ausente [10]', text)
        self.assertIn('excluido twin_a/S3', text)
        self.assertIn('excluido twin_b/S4 sin iniciar', text)
        self.assertIn('cobertura ambos reinicios 6/8 comparables 479/640 ausente 1 tecnico 1 veto 0 '
                      'excluida 79 sin_verificar 80 identidades 95/128', text)
        self.assertIn('Integridad para calidad TWIN FAIL 6/8', text)
        self.assertIn('reinicios 6/8 media_disponible 0.5 exacta 1/2 media_completa N/D', text)


if __name__ == '__main__':
    unittest.main()
