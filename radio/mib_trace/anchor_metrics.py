# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compare paired and fixed runs using preassigned opportunities as denominator."""
from collections import Counter
import json
import hashlib
from pathlib import Path
import sys
from statistics import median
import anchor_host

def need(test, msg):
    if not test:
        raise ValueError(msg)

def med(values):
    return median(values) if values else None

def series(path, image='anchor.bin', host=anchor_host, treatment='anch', warm=8, order='23232323'):
    """Keep missing sessions in denominators and avoid selecting by signal."""
    host.configure()
    data = json.loads(Path(path).read_text())
    need(hashlib.sha256(Path(image).read_bytes()).hexdigest()==data['sha256'].lower(), 'wrong image')
    need(data['order']==order and len(data['sessions'])<=len(order), 'unexpected order')
    nr = len(order)
    valid = 0
    wins = Counter()
    pooled = [Counter(),Counter(),Counter()]
    times = []
    floor = []
    medsum = [[],[],[]]
    print(path,'session | delta | calibration | A B pairs | A B messages | A B summed | A B absolute angle | A B D0 | A B D1')
    for ix,s in enumerate(data['sessions']):
        if s['status']!='complete':
            print(ix+1,s['status'])
            continue
        host.validate(s,ix)
        valid += 1
        ph,js,qs,arm = (s[k] for k in ('ph','join','qual',treatment))
        need(len(ph)==len(js)==len(qs)==len(arm) and len(ph) in (0,96),'length')
        counts = [Counter(),Counter(),Counter()]
        observations = [[],[],[]]
        if ph:
            floor.append(s['dual']['worst']/s['grid']['mhz'])
        for i in range(0,len(ph),2):
            a = arm[i]['b'] if i>=warm else 2
            need(arm[i]['b']==arm[i+1]['b'],'split pair')
            c = counts[a]
            c['pairs'] += 1
            c['hit'] += int(any(j['accepted'] for j in js[i:i+2]))
            for k in (i,i+1):
                p,j,q = ph[k],js[k],qs[k]
                c.update(dict(cap=p['ok'],grant=p['grant'],crc=p['crc'],valid=j['accepted'],
                              sum=j['used'],from_sum=j['accepted']*j['used'],
                              first=(k%2==0)*j['accepted'],veto=p['veto'],invalid=q['invalid']))
                if k:
                    c['drift'] += int(p['step']!=2 or p['dt']<=0)
                    if p['dt']:
                        times.append(p['dt']/(1000*s['grid']['mhz']))
                if p['grant'] and j['trust'] and not q['invalid']:
                    observations[a].append(q)
                    medsum[a].append(q)
        for t,c in zip(pooled,counts):
            t.update(c)
        left,right,cal=counts
        a,b=left['hit'],right['hit']
        wins['A' if a>b else 'B' if b>a else 'tie']+=1
        def feature(q,key):
            return abs(q[key]) if key=='angle' else q[key]
        stats = [med([feature(q,key) for q in grp]) for key in ['angle','d0','d1'] for grp in observations[:2]]
        if stats[0]!=None and stats[1]!=None:
            wins['angle_B']+=int(stats[1]<stats[0])
        print(ix+1,arm[warm].get('delta','-') if arm else '-',
              cal['valid'],a,b,left['valid'],right['valid'],left['from_sum'],right['from_sum'],*stats)
    print('complete',valid,'/',nr,'outcomes',dict(wins))
    for name,c,obs in zip(['A','B','cal'],pooled,medsum):
        print(name,dict(c),'abs angle d0 d1 f01 f23 t01',*[med([abs(q[k]) for q in obs]) for k in ['angle','d0','d1','f01','f23','t01']])
    print('intervals',len(times), min(times,default='-'),max(times,default='-'),'min margin us',min(floor,default='-'))
    return valid==nr and not any(c['veto'] for c in pooled)

if __name__=='__main__':
    sys.exit(0 if series(sys.argv[1]) else 1)
