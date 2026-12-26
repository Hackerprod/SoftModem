"""Compare matched SIB1 decisions and report unobserved slots separately."""
import json
import sys
from collections import Counter
from statistics import median
from rotation_host import validate

sessions = json.load(open(sys.argv[1]))['sessions']
bins = {}
steps = Counter()
for s in sessions:
    if s['status'] != 'complete':
        print(s['index'], s['status'])
        continue
    validate(s)
    pairs = list(zip(s['ph'],s['rot']))
    # Exclude missing pilot angles only for descriptive angle statistics.
    good = [(p,r) for p,r in pairs if r['ready'] and r['trust']]
    raw = sum(p['uper'] * r['trust'] for p,r in pairs)
    alt = sum(r['uper'] for p,r in good)
    steps.update(p['step'] for p,r in pairs[1:])
    print(s['index'],s['mib']['hits40'],len(pairs), len(good), raw, alt,
          *[median(r[k] for p,r in good) if good else '-' for k in ('angle','coh')])
    for p,r in good:
        for key in [('abs mrad',abs(r['angle'])//500*500),('phase',p['phase']),('coherence',r['coh']//100*100)]:
            bins.setdefault(key,Counter()).update(dict(n=1,base=p['uper'],rot=r['uper'],both=p['uper']*r['uper']))
print(steps)
for key in sorted(bins):
    print(*key, *bins[key].values())
