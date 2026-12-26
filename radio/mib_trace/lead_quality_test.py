# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas puras de mediana, diferencias por posicion y media de estratos."""
import unittest
from fractions import Fraction
from types import SimpleNamespace

import lead_quality as lead


class LeadQualityTest(unittest.TestCase):
    """Comprueba invariantes locales sin abrir documentos de captura."""

    def test_median_is_exact_and_keeps_even_halves(self):
        self.assertEqual(lead.median([1, 4]), Fraction(5, 2))
        self.assertEqual(lead.median([8, 2, 5]), Fraction(5, 1))

    def test_quality_forms_weighted_l_and_per_position_differences(self):
        arm = SimpleNamespace(grant=True, n0=1, n1=3, t01=4000, t23=6000, t11=8000,
                              d0=4000, d1=6000, d11=7000)
        measured = lead.quality(arm)
        self.assertEqual(measured['L'], Fraction(11, 20))
        self.assertEqual(measured['D0-D1'], Fraction(-1, 5))
        self.assertEqual(measured['D0-D11'], Fraction(-3, 10))

    def test_equal_weight_strata_do_not_weight_rows_or_skip_empty_strata(self):
        def item(key, hit, previous, actual):
            values = {f'{metric}_{position}': Fraction(value)
                      for metric in lead.BASE_METRICS
                      for position, value in (('previo', previous), ('actual', actual))}
            return {'key': key, 'hit': hit, 'delta': values}

        transitions = [item('x', False, 5, 9), item('x', False, 5, 9),
                       item('x', True, 1, 3), item('x', True, 3, 5),
                       item('y', False, 10, 8), item('y', True, 0, 0),
                       item('solo', False, 999, 999)]
        groups, common, result = lead.common_strata(transitions)
        self.assertEqual((groups, common), (3, 2))
        self.assertEqual(result['T01_previo'], Fraction(13, 2))
        self.assertEqual(result['T01_actual'], Fraction(13, 2))

    def test_transition_requires_adjacent_ph_without_skipping_identity(self):
        class Arm:
            geometry = ('g',)
            grant = True
            accepted = True
            t01 = t23 = t11 = d0 = d1 = d11 = 1
            n0 = n1 = 1

        class Obs:
            def __init__(self, i, identity=False):
                self.i, self.identity, self.lock, self.b_first = i, identity, False, False
                self.a = Arm()

        row = {'ph': [{'i': i, 'step': 6, 'dt': i*100} for i in range(12)],
               'span': [{} for _ in range(12)]}
        row['span'][9]['parity'] = 0
        row['span'][10]['parity'] = 1
        row['span'][11]['parity'] = 0
        # PH10 es identidad. PH11 tampoco puede saltar esa identidad para usar PH9.
        result, reasons, times, prior_hits, current_grants, exhausted = lead.transition_rows(row,
            tuple(Obs(i, i == 8 or i == 10) for i in range(8, 12)), 'a')
        self.assertEqual(result, [])
        self.assertEqual(reasons, {'identidad adyacente': 3})
        self.assertEqual((prior_hits, current_grants, exhausted), (0, 0, 0))
        self.assertEqual(times, [900, 1000, 1100])


if __name__ == '__main__':
    unittest.main()
