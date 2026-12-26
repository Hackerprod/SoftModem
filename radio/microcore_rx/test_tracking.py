"""Regression checks for window scoring and rejection of incomplete telemetry."""
import copy
import json
import unittest
from pathlib import Path
from analyze_adapt import audit

class TrackingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runs=json.loads(Path(__file__).with_name('adaptive_trials.json').read_text())['tests']
        cls.sample=next(t for t in runs if 'acquired=1' in t['out'] and t['cmd'].endswith(' 1'))

    def test_recorded_gap(self):
        result=audit(self.sample)
        self.assertEqual(result['withheld'],8)
        self.assertEqual(result['adaptive'][:2],[53,14])
        self.assertEqual(result['frozen'][:2],[5,1])

    def test_reject_damaged_evidence(self):
        for old,new in [('WINDOW sec=70','LOST sec=70'),('neg=0','neg=1'),
                        ('status=withheld','status=ok'),('BUF ','BROKEN '),
                        ('ARM ','\0ARM '),('END errors=0','END errors=1')]:
            record=copy.copy(self.sample)
            record['out']=record['out'].replace(old,new,1)
            with self.assertRaises(AssertionError):
                audit(record)

if __name__=='__main__':
    unittest.main()
