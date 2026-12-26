# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audit physical grid reuse, complete-pair selection or uninterrupted operation."""
from collections import Counter
import hashlib
import importlib
import json
from pathlib import Path
import sys

from probe_metrics import assess
from smooth_metrics import compare
from smoothhold_metrics import evaluate
from si_integrity import issues

def audit(path,kind):
    """Compare the two SF paths separately and preserve the denominator of each."""
    if kind not in ('reusecheck','reuse','reusehold'):
        raise ValueError('unknown design')
    host = importlib.import_module(kind+'_host')
    image = kind+'.bin'
    data = json.loads(Path(path).read_text())
    if (data['order']!=host.ORDER or len(data['sessions'])>len(host.ORDER) or
            data['sha256'].lower()!=hashlib.sha256(Path(image).read_bytes()).hexdigest()):
        raise ValueError('wrong schedule or image')
    clean = assess(path,host)
    full = len(data['sessions'])==len(host.ORDER)
    seen = {5:Counter(),6:Counter()}
    nominal = Counter()
    shadow = int(kind=='reusecheck')
    for index,r in enumerate(data['sessions']):
        if r['status']!='complete':
            full = False
            continue
        host.validate(r,index)
        errors = issues(r)
        n = r['si']['si_attempts']
        if errors or r['batch']['fallback'] or n!=host.SLOTS:
            print('incomplete coverage',index+1,n,errors,r['batch']['fallback'])
            full = False
        for p in r['ruse']:
            if not (p['shadow']==shadow and p['active']==p['calls']==n and
                    not any(p[k] for k in ('bad','diff','fail')) and
                    p['want2']==p['used2']>0 and p['want3']==p['used3']>0 and
                    p['bins']==shadow*600*n and p['llr']==shadow*8*(p['want2']+p['want3'])):
                full = False
            seen[p['sf']].update({k:v for k,v in p.items() if k not in ('sf','shadow')})
        nominal.update(p['step'] if p['dt']>0 else -1 for p in r['ph'][1:])
    print('reuse',dict(seen),'steps',dict(nominal),'control',clean,'coverage',full)
    if kind=='reuse':
        clean = compare(path,host,image) and clean
    elif kind=='reusehold':
        clean = evaluate(path,host,image) and clean
    print(kind,'PASS' if clean and full else 'FAIL')
    return clean and full

if __name__=='__main__':
    target = Path(sys.argv[1])
    sys.exit(0 if audit(target,sys.argv[2] if len(sys.argv)>2 else target.stem) else 2)
