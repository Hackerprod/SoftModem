# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de calidad PACED con historicos y lecturas exclusivamente sinteticos."""
from contextlib import redirect_stdout
from copy import deepcopy
from fractions import Fraction
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

import midpoint_effect as effect
import midpoint_quality as shared
import midpoint_temporal as temporal
import paced_quality as q
import paced_reader_test as bank
from paced_scope import CONTROL, SERIES, SLOTS
import span_wire


A, B = SERIES


def state():
    """Incluye los puntos de impresion locales para detectar restauraciones incompletas."""
    reader = shared.reader
    return (shared.host, shared.require, reader.SERIES, reader.CONTROL, reader.history,
            reader.check_control, reader.report, shared.sessions.SERIES, reader.host.OUTPUTS,
            reader.host.validate, reader.host.IMAGE, reader.host.check_image,
            *(vars(m).get('print') for m in (shared, temporal, effect)))


def lost_copy(files, name, index, ph):
    """La primera ronda y la copia derivada PH siguen intactas y no reparan la segunda."""
    block = deepcopy(files[name])
    row = block['sessions'][index]
    row['transport']['packets'].pop(SLOTS + ph)
    row['transport']['missing'][1].append(ph)
    return files | {name: block}


class QualityTests(unittest.TestCase):
    """Exige el mismo conjunto de decisiones y una sola admision para todas las tablas."""

    @classmethod
    def setUpClass(cls):
        cls.files = bank.documents()

    def run_report(self, args, files=None):
        """Comprueba el estado del lector incluso si la tabla no llega a imprimirse."""
        before = state()
        try:
            with bank.in_memory(self.files if files is None else files), redirect_stdout(StringIO()) as out:
                code = q.main(args)
        finally:
            self.assertEqual(state(), before)
        return code, out.getvalue()

    def test_paths(self):
        """Rechaza nombres anteriores y pares incompletos antes de leer los historicos."""
        for args in ([A], [B], [B, A], [A, A], [CONTROL, A], [A, 'otro/' + B],
                     ['midpointcheck.json'], ['midpoint_a.json', 'midpoint_b.json']):
            with self.subTest(args=args):
                code, text = self.run_report(args, {})
                self.assertEqual(code, 2)
                self.assertIn('ambos bloques PACED en orden', text)
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas de calidad PACED'):
                q.self_test()

    def test_control(self):
        """Los controles tecnicos se describen pero no producen cruces ni votos."""
        with patch.object(shared.reader, 'evaluate', side_effect=AssertionError):
            code, text = self.run_report([CONTROL])
        self.assertEqual(code, 0)
        self.assertIn('cobertura pacedcheck reinicios 2/2 comparables 160/160', text)
        self.assertIn('Control tecnico PACED PASS sin dictamen de asociacion', text)
        for token in ('temporal ', 'beneficio ', 'indicador ', 'estrato ', 'T11_L ', 'vecinos por', 'MIDPOINT'):
            self.assertNotIn(token, text)

    def test_incomplete_control(self):
        """Una sola perdida de la segunda copia veta el control y bloquea ambas series."""
        files = lost_copy(self.files, CONTROL, 1, 2)
        stats = span_wire.audit_transport(files[CONTROL]['sessions'][1], SLOTS)
        self.assertEqual((stats['y1_packets'], stats['y1_missing']), (207, 1))
        code, text = self.run_report([CONTROL], files)
        self.assertEqual(code, 2)
        self.assertIn('Control tecnico PACED FAIL', text)
        self.assertIn('cobertura pacedcheck reinicios 1/2 comparables 80/160', text)
        with patch.object(shared.quality, 'analyze', side_effect=AssertionError):
            code, text = self.run_report([A, B], files)
        self.assertEqual(code, 2)
        self.assertIn('Diagnostico PACED no verificable.', text)
        self.assertNotIn('archivo paced_a', text)

    def test_complete(self):
        """Valida fase y orden, cuantizacion, vecinos, sesiones, mitades y beneficio."""
        with patch.object(shared.reader, 'evaluate', wraps=shared.reader.evaluate) as audit, \
                patch.object(temporal, 'report', wraps=temporal.report) as time_table, \
                patch.object(effect, 'report', wraps=effect.report) as benefit:
            code, text = self.run_report([A, B])
        self.assertEqual(code, 0)
        audit.assert_called_once_with(Path(B))
        time_table.assert_called_once()
        benefit.assert_called_once()
        rows = time_table.call_args.args[0]
        self.assertIs(rows, benefit.call_args.args[0])
        self.assertEqual([(s.mode, s.inv) for s in rows],
                         [(2, 0), (3, 0), (2, 1), (3, 1), (2, 1), (3, 1), (2, 0), (3, 0)])
        for token in ('PACED diagnostico descriptivo', 'PACED sesiones principales',
                      'Integridad para calidad PACED PASS 8/8', 'Integridad para sesiones PACED PASS 8/8',
                      'cobertura ambos reinicios 8/8 comparables 640/640', 'identidades 128/128',
                      'Evolucion PACED entre mitades', 'temporal ambos pares 320/320',
                      'Beneficio exploratorio PACED.', 'beneficio ambos/cruces pares 2880 B igual 1264 B distinto 1616',
                      'beneficio ambos/L_directo pares 320', 'beneficio ambos/T11B_inverso pares 320',
                      'cuantizacion ambos comparaciones E 327680 ceros_U_W_nuevos_recuperados '
                      '1280 3200 2560 640 recortes_U_W 1920 640'):
            self.assertIn(token, text)
        for group, n in (('11', 360), ('01', 120), ('10', 120), ('00', 40)):
            self.assertIn(f'potencia ambos {group} fiables {n} medianas inicial final 1.25 2', text)
        for arm in ('U', 'W'):
            for status, n in (('acierto', 480), ('fallo', 160)):
                self.assertIn(f'calidad ambos {arm}_{status} fiables {n} R_indefinida 0 medianas '
                              '0.5 8000 1.6 353 454 555 -333 51 152 556 107.8125', text)
            self.assertIn(f'{arm} cruces completos 4/4', text)
            self.assertIn(f'cambio ambos {arm} pares 320 aciertos iniciales finales 240 240 '
                          'ambos_aciertos 208 perdidas 32 recuperaciones 32 ambos_fallos 48 saldo 0', text)
            for field in ('L', 'T11B'):
                for direction in ('mejor', 'peor'):
                    self.assertIn(f'{arm} vecinos por {field} desde {direction} total', text)
        for phase, rv in ((0, 0), (2, 2), (4, 3), (6, 1)):
            for order in ('UW', 'WU'):
                self.assertIn(f'cobertura ambos/{order}/F{phase}/RV{rv} reinicios 4/4 comparables 80/80', text)
        for token in ('pacedcheck', 'MIDPOINT', 'TWIN'):
            self.assertNotIn(token, text)

    def test_incomplete_series(self):
        """B se evalua aunque falle A. Las ausencias y los vetos pierden votos distintos."""
        files = lost_copy(self.files, A, 2, 103)
        files[A]['sessions'][0] = bank.synthetic(grants=set(bank.ALL) - {8, 10})
        code, text = self.run_report([A, B], files)
        self.assertEqual(code, 2)
        for token in ('Integridad para calidad PACED FAIL 7/8', 'cruces completos 3/4',
                      'cobertura ambos reinicios 7/8 comparables 559/640 ausente 1',
                      'identidades 111/128', 'cobertura paced_b reinicios 4/4 comparables 320/320',
                      'temporal ambos pares 279/320', 'temporal paced_a/S3 pares 0/40',
                      'beneficio paced_a/S3 fiables 0/80 ausentes N/D veto', 'beneficio ambos/cruces pares 2511'):
            self.assertIn(token, text)
        for token in ('cambio paced_a/S3', 'beneficio paced_a/S3/cruces', 'estrato paced_a/S3'):
            self.assertNotIn(token, text)

    def test_signed_projection(self):
        """Una proyeccion artificial separa aciertos y fallos de U incluso al invertir el orden."""
        for index in (0, 2):
            row = bank.synthetic(index, A)
            for i in range(8, SLOTS):
                u_hit = i % (5 if bank.old.is_w(i, row['inv']) else 3) != 0
                level = 100 if u_hit else -100
                bank.old.position(row, i, 14, level.to_bytes(2, 'little', signed=True))
            with q.scope():
                q.host.validate(row, index, A)
                s = shared.quality.analyze(A, index, row)
            self.assertEqual(shared.quality.score(s.strata['U'], 'P11B'), 1)
            self.assertEqual(shared.quality.score(s.strata['01_vs_10'], 'P11B'), 1)
            self.assertEqual(shared.quality.score(s.strata['U'], 'L'), Fraction(1, 2))
            self.assertEqual({r.i for r in s.readings}, {i for i in range(8, SLOTS) if (i-8) % 12 >= 2})
            self.assertEqual({r.key[-2] for r in s.readings}, {0, 1})

    def test_restore_on_error(self):
        """Un fallo posterior a la admision revierte el contexto y conserva el nombre historico."""
        msg = 'historico MIDPOINT midpointcheck.json'
        with patch.object(temporal, 'report', side_effect=ValueError(msg)):
            code, text = self.run_report([A, B])
        self.assertEqual(code, 2)
        self.assertIn('Diagnostico PACED no verificable. ' + msg, text)
        self.assertNotIn('Integridad para calidad PACED PASS', text)


if __name__ == '__main__':
    unittest.main()
