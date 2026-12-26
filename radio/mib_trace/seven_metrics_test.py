# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas del denominador, estados y mediana ponderada SEVEN."""
from contextlib import redirect_stdout
from fractions import Fraction
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import seven_metrics as metrics


class SevenMetricsTests(unittest.TestCase):
    """Evita imputar ausencias y conserva ponderaciones racionales."""

    def test_weighted_loss_median_keeps_exact_fraction(self):
        self.assertEqual(metrics._median([Fraction(2500, 1), Fraction(7500, 1)]), '0.50000')

    def test_acquisition_and_decoder_outcomes_are_distinct(self):
        accepted = SimpleNamespace(accepted=True, grant=True)
        exhausted = SimpleNamespace(accepted=False, grant=True)
        absent = SimpleNamespace(accepted=False, grant=False)
        self.assertEqual(tuple(metrics._outcome(value) for value in (accepted, exhausted, absent)),
                         ('acierto', 'agotamiento', 'ausencia'))

    def test_missing_sessions_remain_in_attempt_denominator_and_fail_gate(self):
        data = {'sha256': 'test', 'sessions': []}
        output = StringIO()
        with patch.object(metrics, '_load', return_value=(((data, {}),), ('seven_a.json',))), \
                redirect_stdout(output):
            self.assertFalse(metrics.report('seven_a.json'))
        text = output.getvalue()
        self.assertIn('cobertura programados 4/4 iniciados 0/4 admitidos 0/4', text)
        self.assertIn('direccion FAIL', text)

    def test_joint_matrix_splits_identity_and_comparison_cohorts(self):
        observations = []
        outcomes = [('11', 59), ('10', 3), ('01', 3), ('00', 15)]
        selected = [code for code, count in outcomes for _ in range(count)]
        selected += ['11'] * 8 + ['00'] * 8
        for index, code in enumerate(selected):
            identity = index >= 80
            phase = 2 if identity else (index % 4) * 2
            a_ok, b_ok = code[0] == '1', code[1] == '1'
            a = SimpleNamespace(accepted=a_ok, grant=True, phase=phase,
                                n0=1, n1=1, d0=100, d1=200, t11=300, d11=400)
            b = SimpleNamespace(accepted=b_ok, grant=True, phase=phase,
                                n0=1, n1=1, d0=100, d1=200, t11=300, d11=400)
            observations.append(SimpleNamespace(i=8+index, identity=identity, a=a, b=b,
                                                outcome=code))
        states = {x.i: 2 for x in observations}
        states[8] = 3
        states[88] = 3
        pairs = [(None, None)] * 96
        output = StringIO()
        with patch.object(metrics.wire, '_unpack_c1', return_value=tuple(observations)), \
                patch.object(metrics.wire, 'unpack', return_value=tuple(pairs)), \
                patch.object(metrics.wire, 'witness', side_effect=lambda _row, i: states[i]), \
                redirect_stdout(output):
            item = metrics._session('fixture', {}, None)
        text = output.getvalue()
        self.assertEqual(item['comparisons'], 80)
        self.assertIn('observaciones conjuntas 96 identidades 16 comparaciones 80', text)
        self.assertIn('matriz conjunta fixture 96 11/10/01/00 67 3 3 23', text)
        self.assertIn('matriz fixture comparaciones 80 11/10/01/00 59 3 3 15 estado3 1', text)
        self.assertIn('matriz fixture identidades 16 11/10/01/00 8 0 0 8 estado3 1', text)
        self.assertIn('matriz fase fixture identidades F2 16 11/10/01/00 8 0 0 8', text)
        self.assertNotIn('matriz fase fixture identidades F0', text)

    def test_veto_output_uses_only_known_category(self):
        self.assertEqual(metrics._veto_category('opaque private diagnostic'), 'otro veto validado')
        self.assertEqual(metrics._veto_category('opaque private diagnostic', 'Malformed PROBE counters'),
                         'contadores PROBE malformados')
        output = StringIO()
        with redirect_stdout(output):
            self.assertIsNone(metrics._session('fixture', {}, 'opaque private diagnostic'))
        self.assertIn('categoria otro veto validado', output.getvalue())
        self.assertNotIn('opaque private diagnostic', output.getvalue())
        output = StringIO()
        with redirect_stdout(output):
            self.assertIsNone(metrics._session('sevencheck/S1',
                                                {'status': 'Malformed PROBE counters'},
                                                'opaque private diagnostic'))
        self.assertIn('categoria contadores PROBE malformados', output.getvalue())
        self.assertNotIn('opaque private diagnostic', output.getvalue())

    def test_control_requires_two_valid_rows_even_when_invalid_map_is_empty(self):
        data = {'sha256': 'test', 'sessions': [{}]}
        output = StringIO()
        with patch.object(metrics, '_load', return_value=(((data, {}),), ('sevencheck.json',))), \
                patch.object(metrics, '_session', side_effect=lambda _label, row, _invalid:
                             object() if row is not None else None), \
                redirect_stdout(output):
            self.assertFalse(metrics.report('sevencheck.json'))
        self.assertIn('SEVEN control FAIL validos 1/2', output.getvalue())

    def test_malformed_control_fixture_missing_sessions_fails_closed(self):
        output = StringIO()
        with patch.object(metrics, '_load', return_value=(((dict(sha256='test'), {}),),
                                                           ('sevencheck.json',))), \
                redirect_stdout(output):
            self.assertFalse(metrics.report('sevencheck.json'))
        self.assertIn('Auditoria SEVEN FAIL', output.getvalue())


if __name__ == '__main__':
    unittest.main()
