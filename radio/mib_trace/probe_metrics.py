# SPDX-License-Identifier: AGPL-3.0-or-later
"""Separate projected timing, secondary reference confidence and SI decoding."""
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median
import json
import sys
import probe_host
import smooth_metrics

def relative_us(row, mhz):
    """Undo the filter center, 40 MHz sampling and requested PSS advance."""
    return row['dt'] / mhz + (40 * row['lag'] + 39 + row['phase'])/40 - 150

def assess(path,host=probe_host):
    """Never promote a shadow or silently reinterpret a missed projected probe."""
    data = json.loads(Path(path).read_text())
    host.configure()
    planned = len(host.ORDER)
    votes = Counter()
    measured = defaultdict(list)
    winners = set()
    costs = []
    print('reset first projectedSF | original peaks | shadow | original strong same half | delays us | hits40 age1 age2 pbch cost_ms')
    for ix,r in enumerate(data['sessions']):
        if r['status']!='complete' or not r.get('probe'):
            print(ix+1,'not probed or incomplete')
            continue
        host.validate(r,ix)
        ps = r['probe']
        mhz = r['grid']['mhz']
        cost = ps[0]['ticks'] / (mhz*1000)
        costs.append(cost)
        for p in ps:
            votes['errors'] += int(bool(p['err']))
            if not p['ok']:
                continue
            phase = p['phase']
            strong = p['strong']
            agree = strong and p['half'] and p['same']
            votes['conflict'+str(phase)] += int(strong and not agree)
            votes['alt'+str(phase)] += int(p['alt']>=250000)
            measured[p['sf'],phase].append((p['peak'], p['hit'],p['sss'],agree,relative_us(p,mhz),p['alt']))
        if any(not p['ok'] or p['err'] for p in ps):
            print(ix+1,'missing/error')
            continue
        pair = sorted((p for p in ps if not p['phase']),key=lambda p:p['sf'])
        shadow = sorted((p for p in ps if p['phase']),key=lambda p:p['sf'])
        outcome = ('neither','only5','only0','both')[2*pair[0]['hit']+pair[1]['hit']]
        votes[outcome]+=1
        votes['complete']+=1
        if outcome=='only0':
            winners.add(ps[0]['sf'])
        for a,b in zip(pair,shadow):
            votes['shadow only']+=int(not a['hit'] and b['hit'])
            votes['original only']+=int(a['hit'] and not b['hit'])
            votes['shadow only confirmed']+=int(not a['hit'] and b['hit'] and b['same'] and b['half'] and b['strong'])
            votes['original weak confirmed']+=int(not a['hit'] and a['same'] and a['half'] and a['strong'])
        print(ix+1,ps[0]['sf'],[p['peak'] for p in pair],[p['peak'] for p in shadow],
              [(p['strong'],p['same'],p['half']) for p in pair],
              [round(relative_us(p,mhz),3) for p in pair],
              *[r['mib'][k] for k in ('hits40','age_ms','probe2_ms','pbch_ms')],round(cost,3))
    print('results',dict(votes),'orders among SF0 wins',sorted(winners))
    for key, group in sorted(measured.items()):
        peak,hits,sss,ok,lag,alt = zip(*group)
        print(key,'captured',len(group),'hits',sum(hits),'strict ref',sum(ok),'median PSS SSS',median(peak),median(sss),
              'onset us',*[round(x,4) for x in (min(lag),median(lag),max(lag))],'max alt',max(alt))
    if costs:
        print('additional ms',min(costs),median(costs),max(costs))
    clean = (votes['complete']==planned and not any(votes[k] for k in ('errors','conflict0','conflict20','alt0','alt20')))
    directional = (planned==8 and clean and votes['only0']>=5 and not votes['only5'] and len(winners)==2)
    print('control clean',clean,'directional support',directional)
    return clean

def compare(path,host=probe_host,image='sfprobe.bin'):
    """Keep the protocol distinction between gate evidence and smoothing quality."""
    clean = assess(path,host)
    decision = smooth_metrics.compare(path,host=host,image=image)
    print('SMOOTH selected in PROBE',decision and clean)
    return decision and clean

if __name__=='__main__':
    sys.exit(0 if compare(sys.argv[1]) else 2)
