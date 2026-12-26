# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audit uninterrupted blocks independently of the collection process."""
from collections import Counter
import hashlib
import json
from pathlib import Path
from statistics import median
import sys
import hold_host
from si_integrity import issues

def require(test, reason):
    if not test:
        raise ValueError(reason)

def outcomes(s, left, stop):
    """Count unobserved slots as misses, already accounted for by schedule."""
    t = Counter(scheduled=stop-left)
    ph, js, qs = [s[k][left:stop] for k in ('ph','join','qual')]
    bits = ''.join(str(j['accepted']) for j in js).ljust(stop-left,'0')
    for i,(p,j,q) in enumerate(zip(ph,js,qs)):
        t.update(dict(captured=p['ok'],grant=p['grant'],trust=j['trust'],invalid=q['invalid'],
                      crc=p['crc'],used=j['used'],summed=j['used']*j['accepted'],strict=j['accepted'],
                      veto=p['veto'],first=(i%2==0)*j['accepted']))
    t['pairs'] = sum('1' in bits[k:k+2] for k in range(0,len(bits),2))
    t['blocks'] = sum('1' in bits[k:k+8] for k in range(0,len(bits),8))
    t['mobile'] = sum('1' in bits[k:k+8] for k in range(len(bits)-7))
    t['gap'] = max(map(len,bits.split('1')))
    return t

def evaluate(data,host,order='2323',warm=8,size=96):
    passed = 0
    times = {'start':[],'switch':[],'corrected':[]}
    totals = [Counter(),Counter()]
    require(len(data['sessions'])<=len(order) and data['order']==order,'order')
    print('session delta start_valid start_grants transition_ms | valid grants pair_hits sums summed blocks sliding longest intervals | angle_first_last abs d0 d1 | verdict')
    for index,s in enumerate(data['sessions']):
        if s['status']!='complete':
            print(index+1,s['status'])
            continue
        host.validate(s,index)
        if not s['ph']:
            print(index+1,'no SI')
            continue
        require(len(s['ph'])==size+warm, 'length')
        a=outcomes(s,0,warm)
        b=outcomes(s,warm,warm+size)
        for total,t in zip(totals,[a,b]):
            total.update({k:v for k,v in t.items() if k!='gap'})
        internal=0
        trans=None
        for i,p in enumerate(s['ph'][1:],1):
            section='start' if i<warm else 'switch' if i==warm else 'corrected'
            if p['dt']>0:
                ms = p['dt']/(1000*s['grid']['mhz'])
                times[section].append(ms)
                if i==warm:
                    trans=ms
                if i>warm and p['step']==2:
                    internal+=1
        good=[q for q,j in zip(s['qual'][warm:],s['join'][warm:]) if j['trust'] and not q['invalid']]
        angles=[q['angle'] for q in good]
        qc=[median(angles[:8]),median(angles[-8:]),median(map(abs,angles)),*[median(q[k] for q in good) for k in ('d0','d1')]] if angles else []
        integrity=not issues(s)
        ok=integrity and b['captured']==size and internal==size-1 and b['blocks']==size//8 and b['gap']<=8
        passed+=int(ok)
        print(index+1,s['anch'][warm]['delta'],a['strict'],a['grant'],trans,'|',
              *[b[k] for k in ('strict','grant','pairs','used','summed','blocks','mobile','gap')],internal,'|',*qc,'|',ok)
    for section,values in times.items():
        print(section,len(values),min(values,default=None),max(values,default=None))
    for total in totals:
        print(dict(total))
    print('continuity',passed,'/',len(order))
    return passed==len(order)

def report(path, image='hold.bin',host=hold_host,order='2323',warm=8,size=96):
    data=json.loads(Path(path).read_text())
    require(data['sha256'].lower()==hashlib.sha256(Path(image).read_bytes()).hexdigest(),'hash')
    host.configure()
    return evaluate(data,host,order,warm,size)

if __name__=='__main__':
    sys.exit(0 if report(sys.argv[1]) else 2)
