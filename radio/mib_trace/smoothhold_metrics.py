# SPDX-License-Identifier: AGPL-3.0-or-later
"""Validate unbroken B and report quality in both paths on identical samples."""
from pathlib import Path
import sys
import json
import hold_metrics
import smoothhold_host
from smooth_metrics import paired

def evaluate(path,host=smoothhold_host,image='smoothhold.bin',field='smt',keys=('d0','d1','t01')):
    """Include startup intervals separately from the 96-slot continuity criterion."""
    ok = hold_metrics.report(path,image=image,host=host)
    rows = json.loads(Path(path).read_text())['sessions']
    paired(rows,field,keys)
    for s in rows:
        if s['status']!='complete' or not s.get('ph'):
            print(s['index'],'no opportunities')
            continue
        start = s['ph'][1:9]
        print('startup',s['index'],'correct/7',sum(p['step']==2 and p['dt']>0 for p in start[:7]),
              'transition',start[7]['step'],start[7]['dt'])
    return ok

if __name__ == '__main__':
    sys.exit(0 if evaluate(sys.argv[1]) else 2)
