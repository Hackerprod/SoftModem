# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrastar la forma de los simbolos con signos de repeticiones fisicas."""
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import product
from pathlib import Path
from statistics import median
import hashlib
import importlib
import json
import sys

from probe_metrics import assess
from quality_metrics import require
from si_integrity import issues

DIMS = ('t23','d1','d8','drep','opposite')
RAW = ('d0','f01','f23','t01')


def center(items):
    """Mediana por columna. Las tasas mantienen sus fracciones hasta el informe."""
    return tuple(median(v) for v in zip(*items))


def show(items):
    """Imprimir las magnitudes en las unidades de placa y las tasas en escala 0 a 1."""
    return [round(float(v), 7) if isinstance(v,Fraction) else v for v in items]


def sign(x):
    return int(x>0) - int(x<0)


def contrast(s, i):
    """Verifica que el tramo repetido sea un subconjunto de la parte afectada."""
    q, m, z = [s[k][i] for k in ('qual','smt','sign')]
    E = q['n0'] + q['n1']
    L = 3*(q['k']+4)
    b8 = q['n0'] + 16*q['nr']
    R = E-L
    den = R-z['z']
    require(0 < R <= b8 <= L and R == z['n'] and den > 0, 'missing common repeats')
    require(z['add']+z['fix']+z['both']<=den and q['d0']==m['d0'], 'counter conflict')
    a = (z['t23a'], q['d1'], z['d8a'], z['dra'], Fraction(z['both']+z['fix'], den))
    b = (z['t23b'], m['d1'], z['d8b'], z['drb'], Fraction(z['both']+z['add'], den))
    change = tuple(y-x for x,y in zip(a,b))
    actual = (b if z['b'] else a) + (q['d0'],q['f01'],q['f23'],m['t01'])
    return change, actual, (E,b8,L,R,E-b8), a, b


def vote(change):
    """El sentido de la contradiccion solo vota si los cuatro indicadores coinciden."""
    if not change:
        return 0
    t,d,d8,r,o = change
    return sign(o) if t>0 and d<0 and d8<0 and r<0 else 0


def new_stats():
    """Distingue el analisis por observacion de la funcionalidad por turnos."""
    return dict(geom=Counter(), votes=Counter(), functional=Counter(), counts=Counter(),
                steps=Counter(), grid=Counter(), below=Counter(), sessions=0,
                all=[], paths=[[],[]], arms=[Counter(),Counter()], times=[],
                outcomes=defaultdict(list), bands=defaultdict(list), band_hits=defaultdict(Counter),
                ranks=defaultdict(lambda:[[],[]]))


def detail(ix, s, u):
    """Los dos brazos comparten las medidas aunque solo se decodifique uno."""
    arms = [Counter(),Counter()]
    changes = []
    for i in range(8,len(s['ph'])):
        z,q,p,j = [s[key][i] for key in ('sign','qual','ph','join')]
        b = z['b']
        band = (s['mode'],b,z['parity'])
        target = arms[b]
        target.update(cap=p['ok'], grant=j['trust'], valid=j['accepted'],
                      combined=j['used'], from_sum=j['used']*j['accepted'])
        if not i%2:
            require(not j['used'] and s['sign'][i+1]['b']==b, 'unexpected combination')
            target.update(pairs=1, hit=int(any(x['accepted'] for x in s['join'][i:i+2])),
                          first=j['accepted'], first_grant=j['trust'])
            u['band_hits'][band].update(pairs=1,first=j['accepted'])
        if not j['trust']:
            continue
        delta,values,geometry,early,later = contrast(s,i)
        u['geom'][geometry] += 1
        changes.append(delta)
        u['bands'][band].append(delta)
        u['paths'][0].append(early)
        u['paths'][1].append(later)
        u['grid'][sign(delta[3]),sign(delta[4])] += 1
        for group in [u['counts']] + ([u['below']] if delta[3]<0 else []):
            group.update({k:z[k] for k in ('n','z','both','add','fix')})
            group['grants'] += 1
        if not i%2:
            label = (ix,b,p['phase'],p['rv'],q['rb'],q['nr'],q['k'],q['cfi'])
            u['outcomes'][b,j['accepted']].append(values)
            u['ranks'][label][j['accepted']].append(values)
    dif = center(changes)
    u['all'].extend(changes)
    for b,d in enumerate(arms):
        u['arms'][b].update(d)
    u['votes'][vote(dif)] += 1
    u['functional'][sign(arms[1]['first']-arms[0]['first'])] += 1
    print('reset',ix+1,len(changes),show(dif),'vote',vote(dif),'first hit valid',
          *[[t[k] for k in ('first','hit','valid')] for t in arms])
    return all(t['cap']==44 and t['pairs']==22 for t in arms)


def rank(u):
    """Comparaciones de primera lectura entre aciertos y fallos sin mezclar los brazos."""
    print('first order', *DIMS, *RAW)
    for b in (0,1):
        for h in (1,0):
            values = u['outcomes'][b,h]
            print('first', b, h, len(values),show(center(values)))
        favorable = Counter()
        n = 0
        for key,(miss,hit) in u['ranks'].items():
            if key[1]!=b:
                continue
            for x,y in product(miss,hit):
                n += 1
                for k,(v,w) in enumerate(zip(x,y)):
                    direction = 1 if k in (0,6,7,8) else -1
                    favorable[k] += int((w-v)*direction>0) + int(w==v)/2
        print('strata', b, n, [favorable[k] for k in range(9)])


def audit(path,kind):
    """Evaluar cobertura, coherencia, cambios de signo y primeras lecturas por separado."""
    host = importlib.import_module(kind+'_host')
    host.configure()
    data = json.loads(Path(path).read_text(encoding='utf8'))
    rows = data['sessions']
    require(data['order']==host.ORDER=='23232323' and len(rows)<=8,'order')
    require(data['sha256'].lower()==hashlib.sha256(Path(kind+'.bin').read_bytes()).hexdigest(),'image')
    control = assess(path,host)
    clean = len(rows)==8
    u = new_stats()
    transport = Counter()
    for ix,s in enumerate(rows):
        if s['status']!='complete':
            print('missing',ix+1,s['status'])
            clean = False
            continue
        host.validate(s,ix)
        trans = s['transport']
        transport.update(valid=len(trans['packets']),damaged=trans['damaged'],
                         missing=sum(map(len,trans['missing'])),slots=trans['count'])
        errors = issues(s)
        n = s['si']['si_attempts']
        if (errors or n!=host.SLOTS or s['batch']['fallback'] or
                any(r['active']!=n or r['fail'] or r['shadow'] for r in s['ruse'])):
            print('incomplete',ix+1,errors,n)
            clean=False
        u['steps'].update(p['step'] if p['dt']>0 else -1 for p in s['ph'][1:])
        u['times'].extend(p['dt']/(s['grid']['mhz']*1000) for p in s['ph'][1:])
        if not detail(ix,s,u):
            clean=False
        u['sessions']+=1
    counts=u['counts']
    for ix,k in enumerate(DIMS):
        print(k, 'signs', dict(Counter(sign(x[ix]) for x in u['all'])))
    print('geometry E B8 L R affected',dict(u['geom']))
    print('transport',dict(transport))
    print('Drep by opposite, rows and columns -1 0 +1',
          [[u['grid'][i,j] for j in (-1,0,1)] for i in (-1,0,1)])
    print('counts',dict(counts),'lower Drep',dict(u['below']))
    for key in sorted(u['bands']):
        print('mode arm parity',key,len(u['bands'][key]),show(center(u['bands'][key])),
              'first / turns',u['band_hits'][key]['first'],u['band_hits'][key]['pairs'])
    rank(u)
    a,b = u['arms']
    for arm,t in enumerate((a,b)):
        print('arm',arm,dict(t),show(center(u['paths'][arm])))
    dif = center(u['all'])
    direction = vote(dif)
    print('overall',len(u['all']),show(dif),'votes',dict(u['votes']),'initial wins',dict(u['functional']))
    ticks = u['times']
    print('steps',dict(u['steps']),min(ticks,default=None),max(ticks,default=None))
    intact = (clean and control and u['sessions']==8 and transport['slots']==768 and
              all(t['pairs']==176 and t['cap']==352 for t in (a,b)) and
              u['steps']==Counter({2:760}))
    supported = (intact and direction!=0 and u['votes'][direction]>=5 and
                 (counts['add']-counts['fix'])*direction>0)
    matched = supported and (u['below']['add']-u['below']['fix'])*direction>0
    predicted = (supported and u['functional'][-direction]>=5 and
                 (a['first']-b['first'])*direction>0 and (a['hit']-b['hit'])*direction>=0)
    print('coverage',clean,'controls',control,'intact',intact,
          'diagnosis',({1:'conflict',-1:'concordant'}.get(direction) if supported else 'inconclusive'),
          'same-grant balance',matched,'functional support',predicted,'no promotion')
    return intact


if __name__=='__main__':
    path=Path(sys.argv[1])
    sys.exit(0 if audit(path,sys.argv[2] if len(sys.argv)>2 else path.stem) else 2)
