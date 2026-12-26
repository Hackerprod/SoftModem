# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de archivo y denominadores EARLY sin datos de radio."""
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import early_metrics as metrics


class EarlyMetricsTests(unittest.TestCase):
    """Fija admission de control y clasificacion de resultados sin imputar."""

    def test_assignment_and_decoding_are_separate(self):
        accepted = SimpleNamespace(grant=True, accepted=True)
        exhausted = SimpleNamespace(grant=True, accepted=False)
        absent = SimpleNamespace(grant=False, accepted=False)
        self.assertEqual(metrics._accepted(accepted), (True, True))
        self.assertEqual(metrics._accepted(exhausted), (True, False))
        self.assertEqual(metrics._accepted(absent), (False, False))

    def test_summary_splits_identity_and_comparison_denominators(self):
        observations = []
        quality = []
        for index in range(96):
            identity = index >= 80
            a = SimpleNamespace(grant=True, accepted=index % 2 == 0)
            b = SimpleNamespace(grant=True, accepted=index % 3 == 0)
            observations.append(SimpleNamespace(identity=identity, a=a, b=b))
            quality.append((None, (101, 102, 201, 301)))
        cohorts, totals, groups = metrics._summary(observations, quality)
        self.assertEqual(cohorts['identidades']['n'], 16)
        self.assertEqual(cohorts['contrastes']['n'], 80)
        self.assertEqual(totals[('A', 'asignacion')], 96)
        self.assertEqual(groups[0], {'DeA': 101, 'DeB': 102, 'Dm': 201, 'I04': 301})

    def test_summary_omits_missing_quality_sentinel(self):
        observations = [SimpleNamespace(identity=index >= 80,
                                        a=SimpleNamespace(grant=False, accepted=False),
                                        b=SimpleNamespace(grant=False, accepted=False))
                        for index in range(96)]
        quality = [(None, (4095, 4095, 4095, 4095)) for _ in observations]
        _, totals, groups = metrics._summary(observations, quality)
        self.assertEqual(totals[('A', 'asignacion')], 0)
        self.assertTrue(all(value is None for value in groups[0].values()))

    def test_file_control_requires_both_admitted_attempts(self):
        data = {'sessions': [{}, {}]}
        out = StringIO()
        with patch.object(metrics.gate, 'read_series', return_value=(data, {})), \
                patch.object(metrics, '_session', side_effect=lambda _label, row, _veto: object()), \
                redirect_stdout(out):
            self.assertTrue(metrics.report('earlycheck.json'))
        self.assertIn('EARLY control PASS validos 2/2', out.getvalue())

    def test_file_control_veto_fails_closed(self):
        data = {'sessions': [{}, {}]}
        out = StringIO()
        with patch.object(metrics.gate, 'read_series', return_value=(data, {1: 'control invalido'})), \
                patch.object(metrics, '_session', side_effect=lambda _label, row, veto:
                             object() if veto is None else None), redirect_stdout(out):
            self.assertFalse(metrics.report('earlycheck.json'))
        self.assertIn('EARLY control FAIL validos 1/2', out.getvalue())

    def test_missing_file_attempts_stay_in_the_scheduled_denominator(self):
        data = {'sessions': []}
        out = StringIO()
        with patch.object(metrics.gate, 'read_series', return_value=(data, {0: 'sin iniciar', 1: 'sin iniciar'})), \
                redirect_stdout(out):
            self.assertFalse(metrics.report('earlycheck.json'))
        self.assertIn('programados 2 iniciados 0', out.getvalue())
        self.assertIn('EARLY control FAIL validos 0/2', out.getvalue())


if __name__ == '__main__':
    unittest.main()
