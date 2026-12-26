"""Measure continuity independently from collector exit status."""
from pathlib import Path
import hashlib
import json
import sys

data = json.loads(Path(sys.argv[1]).read_text())
if data['sha256'].lower() != hashlib.sha256(Path('sustain.bin').read_bytes()).hexdigest():
    raise ValueError('unexpected firmware')
if data['order'] != '2323' or len(data['sessions']) != 4:
    raise ValueError('incomplete series')

passed = 0
for i, s in enumerate(data['sessions']):
    if s['status'] != 'complete':
        print(i+1, 'missing',s['status'])
        continue
    rows = s['ph']
    joins = s['join']
    assert len(rows) == len(joins) and s['mode'] == 2 + i%2 and s['inv'] == 0
    assert all(j['mix'] == 1 for j in joins)
    bits = ''.join(str(j['accepted']) for j in joins).ljust(96,'0')
    def covered(width, stride):
        return sum('1' in bits[k:k+width] for k in range(0,97-width,stride))
    longest = max(map(len, bits.split('1')))
    gaps = [p['dt']/(1000*s['grid']['mhz']) for p in rows[1:] if p['step']==2 and p['dt']>0]
    captured = sum(p['ok'] for p in rows)
    controls = sum(p['veto'] for p in rows)
    sums = sum(j['used'] for j in joins)
    valid = sum(j['accepted'] * j['used'] for j in joins)
    ok = captured == 96 and len(gaps)==95 and covered(8,8)==12 and longest<=8 and not controls
    passed += ok
    print(i+1, captured,len(gaps),min(gaps,default=None),max(gaps,default=None),sums,valid,bits.count('1'),covered(2,2),covered(8,8),covered(8,1),longest,controls,ok)
print('continuity',passed,'/4')
sys.exit(0 if passed==4 else 2)
