# SPDX-License-Identifier: AGPL-3.0-or-later
"""Inspect public SI negative controls, consistency and measured timing."""
import json
from pathlib import Path
import sys

def issues(s):
    """Keep conflicting, undecided and missing assignments distinct."""
    if s.get('status')!='complete':
        return ['incomplete']
    errors = []
    for section, keys in [('si',['si_errors']),('batch',['err','d5','d6']),
                          ('full',['errors','conflict0','conflict1','mismatch','bad0','bad1']),
                          ('hyp',['uncertain','h4','h5','h7','h9']),
                          ('mib',['errors','alloc_error','decode_errors'])]:
        for key in keys:
            if s[section][key]:
                errors.append(section+'.'+key)
    m = s['mask']
    if any(m[f'm1_{i}'] for i in range(1,16)) or any(p['veto'] for p in s['ph']):
        errors.append('SF6')
    if any(m[f'a{c}{g}'] for c in range(5) for g in (1,2,3) if c!=g):
        errors.append('mask disagreement with grant')
    if m['m1_0']!=s['si']['si_attempts'] or sum(m[f'm0_{i}'] for i in range(16))!=m['m1_0']:
        errors.append('mask counts')
    if sum(p['grant'] for p in s['ph'])!=sum(j['trust'] for j in s['join']):
        errors.append('untrusted assignment')
    if s['si']['si_crc']!=sum(j['accepted'] for j in s['join']):
        errors.append('CRC without strict acceptance')
    for p,j in zip(s['ph'],s['join']):
        if p['grant'] and (p['phase'] not in (0,2,4,6) or p['rv']!=(0,2,3,1)[p['phase']//2]):
            errors.append('RV')
            break
    return errors

if __name__=='__main__':
    for path in sys.argv[1:]:
        ss = json.loads(Path(path).read_text())['sessions']
        print(path,[(s['index'],issues(s)) for s in ss if issues(s)])
