# SPDX-License-Identifier: AGPL-3.0-or-later
"""Orden relativo de pilotos y dispersion entre aciertos y fallos sin combinar."""
from collections import Counter, defaultdict
from importlib import import_module
from itertools import product
from pathlib import Path
from statistics import median
import sys

from span_metrics import controls, match


def strata(row):
    """La primera lectura evita condicionar la calidad a una suma anterior."""
    pairs=defaultdict(lambda:[[], []])
    for i in range(8,len(row['ph']),2):
        j=row['join'][i]
        if not j['trust']:
            continue
        z,q,p=(row[k][i] for k in ('span','qual','ph'))
        label=(z['b'],p['phase'],p['rv'],q['rb'],q['nr'],q['k'],q['cfi'])
        d0,d1,t01,t23,d11,_,_,_,t11=match(row,i)[1]
        pairs[label][j['accepted']].append((t11,d11,t23,d1,t01,d0))
    return pairs


def concordance(groups, key, arm):
    """Contar acuerdos, desacuerdos y empates con las medidas sin redondear de nuevo."""
    t=Counter()
    for label,(miss,hit) in groups.items():
        if label[0]!=arm:
            continue
        for x,y in product(miss,hit):
            if x[key]==y[key] or x[key+1]==y[key+1]:
                t['tie']+=1
                continue
            pilot, data = y[key]>x[key], y[key+1]<x[key+1]
            category = ('neither','pilot','data','both')[int(pilot)+2*int(data)]
            t[category]+=1
    return t


def summary(path):
    """No combinar una sesion de comprobacion con las de seleccion o continuidad."""
    host=import_module(path.stem+'_host')
    rows, passed=controls(path,host)
    use=[s for s in rows if s['status']=='complete' and s.get('ph')]
    print('controls',passed,'observed',len(use),'planned',len(host.ORDER))
    for arm in (0,1):
        groups=[strata(r) for r in use]
        for key, label in [(0,'T11/D11'),(2,'T23/D1'),(4,'T01/D0')]:
            results=[concordance(g,key,arm) for g in groups]
            pooled=sum(results,Counter())
            eligible=[v for v in results if v['data']+v['pilot']>0]
            print('within',arm,label,dict(pooled),'dispersion wins',
                  sum(v['data']>v['pilot'] for v in eligible),'of',len(eligible))
        for mode in (2,3):
            for accepted in (1,0):
                cases=[v for g,r in zip(groups,use) if r['mode']==mode
                       for label, observed in g.items() if label[0]==arm for v in observed[accepted]]
                if cases:
                    print('phase',mode,arm,accepted,len(cases),*[median(v) for v in zip(*cases)])


if __name__=='__main__':
    summary(Path(sys.argv[1]))
