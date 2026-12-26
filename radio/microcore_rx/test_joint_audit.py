"""Test the physical-trace audit and the independent numerical replay."""
from pathlib import Path
import unittest
import json
from analyze_joint import audit
from replay_joint import replay

LOG=Path(__file__).with_name('joint_logs')

class JointTests(unittest.TestCase):
    def test_all_final_logs(self):
        acquired=0
        for row in json.loads((LOG/'index.json').read_text()):
            if row['build']!='joint':
                continue
            data=(LOG/row['log']).read_text(encoding='utf-8-sig')
            result=audit(data)
            if result is not None:
                self.assertEqual(replay(data),(36,result['updates']))
                acquired+=1
        self.assertGreater(acquired,0)

    def test_integrity(self):
        data=(LOG/'joint-20261223031722.txt').read_text()
        for before,after in (('BUF ','MISSING '),('cp=','\x00cp='),('neg=0','neg=1'),
                             ('WINDOW sec=180','SKIP sec=180'),('order=0','order=6'),
                             ('SEGMENT 3','SEGMENT 1')):
            with self.assertRaises(AssertionError):
                audit(data.replace(before,after,1))

    def test_filter_state(self):
        data=(LOG/'joint-20261223031722.txt').read_text()
        with self.assertRaises(AssertionError):
            replay(data.replace('slow=', 'slow=99999 unused=',1))

if __name__=='__main__':
    unittest.main()
