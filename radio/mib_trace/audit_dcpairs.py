"""Separate historical confirmations from exact-pair validity gains on the same captures."""
import json,sys,hashlib
from pathlib import Path
from audit_frontstats import check
from audit_pbch import pairs

def outcomes(t,label):
    print(label,len(t))
    for i,j in [(1,4),(2,8)]:
        w=[r for r in t if r['try']&(i|j)==(i|j)]
        print(i,j,'N',len(w),'valid',pairs(w,i,j),'confirmed',pairs([{'valid':r['confirmed']} for r in w],i,j))

def run(p):
    d=json.loads(Path(p).read_text())
    assert d['sha256']==hashlib.sha256(Path('dcprobe.bin').read_bytes()).hexdigest()
    assert len(d['sessions'])==(1 if 'repeat' in p else 2)
    for s in d['sessions']:
        check(s,True)
        w=[r for r in s['trace'] if r['arm']==1 and r['stage']==4 and r['try']&10==10]
        outcomes(w,'all')
        outcomes([r for r in w if abs(r['measured_mhz'])>=2450000],'high instantaneous')
        outcomes([r for r in w if r['med_mhz']!=-2**31 and abs(r['med_mhz'])>=2450000],'high median')
        print('excluded of 366',366-len(w),'internal',sum(r['internal'].bit_count() for r in s['trace']))
if __name__=='__main__':
    for p in sys.argv[1:]:run(p)

