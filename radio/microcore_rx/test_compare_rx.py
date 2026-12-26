"""Regression tests for trial parsing and MIB verification."""

import json
import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import compare_rx


class CompareRxTests(unittest.TestCase):
    """Check real capture results and reject incomplete MIB evidence."""

    def test_trials_only_runs_four_and_five_have_verified_mib(self):
        trials = json.loads(Path("trials.json").read_text(encoding="utf-8"))["tests"]
        verified = [i for i, trial in enumerate(trials, 1)
                    if compare_rx.analyze(trial)[1]]
        self.assertEqual([4, 5], verified)

    def test_missing_mib_fields_are_not_verified(self):
        trial = {"exit": 0, "out": "MIB errors=0 branch_fixed=1/1/1"}
        self.assertFalse(compare_rx.analyze(trial)[1])

    def test_nonzero_errors_are_not_verified(self):
        trial = {"exit": 0, "out": (
            "MIB errors=1 branch_fixed=1/1/1 coherent=1/0/0 "
            "negative=0/0/0 mib_nprb=50/0/0 mib_ports=4/0/0 age_first_ms=1")}
        self.assertFalse(compare_rx.analyze(trial)[1])

    def test_malformed_triplet_is_not_verified(self):
        trial = {"exit": 0, "out": (
            "MIB errors=0 branch_fixed=1/1 coherent=1/0/0 "
            "negative=0/0/0 mib_nprb=50/0/0 mib_ports=4/0/0 age_first_ms=1")}
        self.assertFalse(compare_rx.analyze(trial)[1])

    def test_zero_age_is_valid(self):
        trial = {"exit": 0, "out": (
            "MIB errors=0 branch_fixed=2/2/1 coherent=1/0/0 "
            "negative=0/0/0 mib_nprb=50/0/0 mib_ports=4/0/0 age_first_ms=0")}
        self.assertTrue(compare_rx.analyze(trial)[1])

    def test_fixed_branch_requires_two_valid_crcs(self):
        trial = {"exit": 0, "out": (
            "MIB errors=0 branch_fixed=2/1/1 coherent=1/0/0 "
            "negative=0/0/0 mib_nprb=50/0/0 mib_ports=4/0/0 age_first_ms=0")}
        self.assertFalse(compare_rx.analyze(trial)[1])

    def test_summary_counts_matching_runs_not_match_total(self):
        capture = io.StringIO()
        with redirect_stdout(capture):
            compare_rx.main("trials.json")
        self.assertIn("runs_with_matches=3", capture.getvalue())


if __name__ == "__main__":
    unittest.main()
