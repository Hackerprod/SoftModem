# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas en memoria del resumen de calidad PRISM."""
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import prism_metrics as metrics
import prism_wire as wire


class PrismMetricsTests(unittest.TestCase):
    """Confirma denominadores por desenlace y tratamiento separado de sentinelas."""

    def test_codes_are_scaled_by_126(self):
        self.assertEqual(metrics._fmt(63), '0.5000')
        self.assertEqual(metrics._range([0, 126]), '0.0000..1.0000')
        self.assertEqual(metrics._fmt(None), 'N/D')

    def test_prism_verdict_keeps_only_one_final_decision(self):
        buffer = StringIO()
        with patch.object(metrics, '_BASE_VERDICT', lambda rows: print('Contraste ulterior old')), \
                redirect_stdout(buffer):
            metrics._verdict([])
        output = buffer.getvalue()
        self.assertNotIn('Contraste ulterior old', output)
        self.assertEqual(output.count('Contraste posterior de seleccion PRISM'), 1)

    def test_quality_reports_each_route_and_outcome(self):
        success = SimpleNamespace(accepted=True, grant=True, cfi=1)
        exhausted = SimpleNamespace(accepted=False, grant=True, cfi=1)
        absent = SimpleNamespace(accepted=False, grant=False, cfi=0)
        observations = [SimpleNamespace(a=success, b=exhausted, identity=False),
                        SimpleNamespace(a=absent, b=success, identity=True)]
        pairs = [(wire.Measurement(1, False, 1, 2, 63, 126),
                  wire.Measurement(1, False, 1, 2, 127, 127)),
                 (wire.Measurement(1, True, 0, 0, 127, 63),
                  wire.Measurement(1, False, 1, 2, 31, 127))]
        buffer = StringIO()
        with patch.object(metrics, '_values', return_value=iter((('A/S1', None, observations, pairs),))), \
                redirect_stdout(buffer):
            metrics.quality('unused')
        output = buffer.getvalue()
        self.assertIn('PRISM C/D A/S1 A comparacion acierto n 1', output)
        self.assertIn('PRISM C/D A/S1 B comparacion agotamiento n 1', output)
        self.assertIn('PRISM C/D A/S1 A identidad ausencia n 1', output)
        self.assertIn('PRISM C/D A/S1 A identidad ausencia n 1 C127 0 D127 1', output)
        self.assertIn('PRISM C/D A/S1 B identidad acierto n 1 C127 1 D127 0', output)


if __name__ == '__main__':
    unittest.main()
