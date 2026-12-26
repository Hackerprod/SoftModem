# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas sinteticas en memoria para los contrastes de pilotos PRISM."""
from types import SimpleNamespace
import unittest

import pilot_prism_contrasts as prism


class ContrastTests(unittest.TestCase):
    """Comprueba clases, estratos, sentinelas y signos sin abrir capturas."""

    def test_mask_classes(self):
        self.assertEqual(prism.mask_class(0, 2), 'vacia')
        self.assertEqual(prism.mask_class(3, 2), 'multiple')
        self.assertEqual(prism.mask_class(2, 2), 'unica_coincidente')
        self.assertEqual(prism.mask_class(1, 2), 'unica_discrepante')

    def test_matched_accepted_minus_discrepant_and_prefix(self):
        rows = [
            {'phase': 0, 'order': 'AB', 'parity': 0, 'prefix': False,
             'outcome': 'acierto', 'absence': None, 'value': 0.8},
            {'phase': 0, 'order': 'AB', 'parity': 0, 'prefix': False,
             'outcome': 'ausencia', 'absence': 'unica_discrepante', 'value': 0.3},
            {'phase': 0, 'order': 'AB', 'parity': 0, 'prefix': True,
             'outcome': 'acierto', 'absence': None, 'value': 0.7},
            {'phase': 0, 'order': 'AB', 'parity': 0, 'prefix': True,
             'outcome': 'ausencia', 'absence': 'unica_discrepante', 'value': 0.1},
        ]
        got = prism._matched(rows, lambda r: r['outcome'] == 'acierto',
            lambda r: r['absence'] == 'unica_discrepante',
            lambda r: (r['phase'], r['order'], r['parity'], r['prefix']), lambda r: r['value'])
        self.assertEqual(got['common'], 2)
        self.assertAlmostEqual(got['delta'], 0.55)

    def test_sentinel_is_local_to_measure(self):
        measure = SimpleNamespace(c=127, d=63, merit=5000, margin=2500)
        self.assertIsNone(prism._finite(measure, 'c'))
        self.assertEqual(prism._finite(measure, 'd'), 0.5)
        self.assertEqual(prism._finite(measure, 'merit'), 0.5)
        self.assertEqual(prism._finite(measure, 'margin'), 0.25)

    def test_lower_uses_component_weights(self):
        arm = SimpleNamespace(n0=1, n1=3, d0=0, d1=prism.SCALE)
        self.assertEqual(prism._lower(arm), 0.75)

    def test_sign_ties_are_separate_from_disagreement(self):
        self.assertEqual(prism._agreement((1, 1)), 0)
        self.assertEqual(prism._agreement((1, -1)), 1)
        self.assertEqual(prism._agreement((0, 1)), 2)
        self.assertEqual(prism._agreement(None), 3)


if __name__ == '__main__':
    unittest.main()
