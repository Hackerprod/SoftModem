# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba la identidad de las rejillas antes de decidir sobre el ajuste de pilotos."""
from collections import Counter
from contextlib import redirect_stdout
from importlib import import_module
from pathlib import Path
from statistics import median
import hashlib
import io
import json
import sys

from epoch_metrics import DIMS, READ, centers, gain, longest, score, state
from probe_metrics import assess
from quality_metrics import require
from si_integrity import issues


def match(row, i):
    """Ninguna de estas predicciones se entrena en los pilotos de s11."""
    q, m, z = (row[k][i] for k in ('qual', 'smt', 'span'))
    total = q['n0'] + q['n1']
    first, n = q['n0'] + 80*q['nr'], z['tail16']*16
    require(total == first + n and n == q['nr']*64 > 0, 'bad tail geometry')
    require(z['updates11']==0 and z['held11']==4*q['nr'] and
            z['edge']==2+2*(q['rb'] < 25 < q['rb']+q['nr']), 'bad held out references')
    a = (q['d0'], q['d1'], q['t01'], z['t23a'], z['t11a'], z['d11a'])
    b = (m['d0'], m['d1'], m['t01'], z['t23b'], z['t11b'], z['d11b'])
    selected = b if z['b'] else a
    actual = selected[:4] + (selected[5], q['f01'], q['f23'], abs(q['angle']), selected[4])
    return tuple(y-x for x,y in zip(a,b)), actual, (total, first, n)


def compare_bank(s, shadow):
    """Cubrir cada posicion, tenga o no mensaje, e incluir el coste del borrado."""
    c = s['bank']
    n = s['si']['si_attempts']
    ok = (c['shadow']==int(shadow) and n==c['n']==c['ok']==c['clear'] and
          c['put']==c['get']==3*n and not c['bad'] and not c['err'] and
          c['cmp']==(1800*n if shadow else 0))
    totals = tuple(c[k] for k in ('orig','save','load','wipe'))
    ok &= all(t>0 for t in totals[1:]) and n>0
    if shadow:
        ok &= totals[0]>sum(totals[1:])
    else:
        ok &= totals[0]==0
    us = tuple(round(x/(n*s['grid']['mhz']),3) if n else None for x in totals)
    net = ((totals[0]-sum(totals[1:]))/(n*s['grid']['mhz']) if n and shadow else None)
    print('bank',s['index'],c['n'],c['cmp'],c['bad'], 'us per inspection',us,
          'net',round(net,3) if net is not None else None,'valid',ok)
    return bool(ok)


def continuity(row):
    """Declarar la racha completa, los intervalos y los doce bloques de HOLD."""
    ph, joins = row['ph'], row['join']
    v = [j['accepted'] for j in joins[8:]]
    fixed = [sum(v[i:i+8]) for i in range(0,len(v),8)]
    moving = [sum(v[i:i+8]) for i in range(len(v)-7)]
    nominal = sum(p['step']==2 and p['dt']>0 for p in ph[9:])
    streak = longest(v)
    print('hold',row['index'],'startup',[p['step'] for p in ph[1:8]],
          'transition',ph[8]['step'],'intervals',nominal,'fixed',fixed,
          'sliding',sum(map(bool,moving)),len(moving),'streak',streak)
    return dict(passed=int(len(v)==96 and nominal==95 and all(fixed) and streak<=8),
                fixed=sum(map(bool,fixed)),rolling=sum(map(bool,moving)),intervals=nominal)


def detail(s, ix, u, hold, compare=match):
    """Las dos ramas se miden en cada asignacion y solo una se decodifica."""
    ph, joins = s['ph'], s['join']
    groups = (Counter(), Counter())
    changes = []
    u['cal'].update(attempts=8, trusted=sum(j['trust'] for j in joins[:8]),
                    accepted=sum(j['accepted'] for j in joins[:8]))
    for i in range(8,len(ph)):
        q,z,p,j=(s[k][i] for k in ('qual','span','ph','join'))
        arm = z['b']
        g = groups[arm]
        g.update(cap=p['ok'], trusted=j['trust'], accepted=j['accepted'],
                 combined=j['used'], from_sum=j['accepted']*j['used'])
        if not i%2:
            require(not j['used'] and arm==s['span'][i+1]['b'], 'mixed attempts')
            band = (s['mode'],arm,z['parity'])
            for dest in (g,u['bands'][band]):
                dest.update(planned=1, first=j['accepted'], failed=j['trust']-j['accepted'],
                    absent=1-j['trust'], pair=int(bool(j['accepted'] or joins[i+1]['accepted'])))
        if not j['trust']:
            continue
        dif, actual, geom = compare(s,i)
        changes.append(dif)
        u['table'].update({k:z[k] for k in ('n4','n8','n23','held11','edge','updates11')})
        u['geometry'][geom] += 1
        u['signs'][dif[4]>0,dif[5]<0] += 1
        if not i%2:
            key=(ix,arm,p['phase'],p['rv'],q['rb'],q['nr'],q['k'],q['cfi'])
            u['subsets'][arm,j['accepted']].append(actual)
            u['ranks'][key][j['accepted']].append(actual)
    a,b = groups
    u['all'].extend(changes)
    mid=centers(changes)
    vote=int(len(mid)==6 and all(gain(mid)))
    u['votes'].update(quality=vote, pairs=int(b['pair']>a['pair']), first=int(b['first']>a['first']))
    for arm in (0,1):
        u['arms'][arm].update(groups[arm])
    steps=Counter(p['step'] if p['dt']>0 else -1 for p in ph[1:])
    u['intervals'].update(steps)
    u['times'].extend(p['dt']/(s['grid']['mhz']*1000) for p in ph[1:])
    print('reset',ix+1,len(changes),mid,'vote',vote,'first fail absent pair accepted',
          *[[x[k] for k in ('first','failed','absent','pair','accepted')] for x in groups],
          'steps',dict(steps),'margin us',round(s['dual']['worst']/s['grid']['mhz'],3))
    if hold:
        u['held'].update(continuity(s))
        return b['cap']==96 and b['planned']==48 and not a['cap']
    return all(x['cap']==44 and x['planned']==22 for x in groups)


def ranking(u):
    """Emparejar primeras lecturas con la misma fase, geometria, RV y CFI."""
    print('first order', *READ, 't11')
    for arm, counts in enumerate(u['arms']):
        for hit in (1,0):
            v=u['subsets'][arm,hit]
            print('first',arm,hit,len(v),centers(v))
        groups=[v for k,v in u['ranks'].items() if k[1]==arm]
        n,wins=score((([x[:-1] for x in miss], [y[:-1] for y in hit]) for miss,hit in groups))
        t=sum((y[-1]>x[-1])+(y[-1]==x[-1])/2 for miss,hit in groups for x in miss for y in hit)
        print('matched',arm,n,wins+[t])
        print('arm',arm,dict(counts))


def controls(path, host):
    """Comprobar imagen y vetos de las dos fases de ambos sondeos."""
    host.configure()
    data=json.loads(path.read_text(encoding='utf8'))
    require(data['order']==host.ORDER and len(data['sessions'])<=len(host.ORDER),'order')
    require(data['sha256'].lower()==hashlib.sha256(path.with_suffix('.bin').read_bytes()).hexdigest(),
            'wrong image')
    return data['sessions'], assess(path,host)


def inspect(path, kind, compare=match, bank=compare_bank):
    """Distinguir las series sombra, cruzada y continua, sin combinar muestras."""
    host=import_module(kind+'_host')
    rows,control=controls(path,host)
    hold=host.SLOTS==104
    shadow=host.ORDER=='23'
    order='2323' if hold else '23' if shadow else '23232323'
    require(host.ORDER==order and host.SLOTS==(104 if hold else 96),'wrong schedule')
    trials=len(order)
    total=trials*host.SLOTS
    u=state()
    clean=len(rows)==trials
    counters=Counter()
    print('changes', *DIMS)
    for ix,s in enumerate(rows):
        if s['status']!='complete':
            print('missing',ix+1,s['status'])
            clean=False
            continue
        host.validate(s,ix)
        trans=s['transport']
        u['transport'].update(valid=len(trans['packets']),damaged=trans['damaged'],
            missing=sum(map(len,trans['missing'])),slots=trans['count'],errors=trans['err'])
        errors=issues(s)
        n=s['si']['si_attempts']
        if (errors or n!=host.SLOTS or s['batch']['fallback'] or
                len(s['ph'])!=host.SLOTS or any(not p['ok'] or not p['work'] for p in s['ph']) or
                sorted(r['sf'] for r in s['ruse']) != [5,6] or
                any(r['active']!=n or r['fail'] or r['shadow'] for r in s['ruse'])):
            print('incomplete',ix+1,errors,n)
            clean=False
        for p in s['probe']:
            if not p['ok'] or p['err'] or p['alt'] >= 250000:
                print('probe conflict', ix+1, p['sf'],p['phase'],p['alt'])
                clean=False
            u['probes'][p['sf'],p['phase']]+=1
        if not bank(s,shadow):
            clean=False
        counters.update(s['bank'])
        if not s['ph'] or not detail(s,ix,u,hold,compare):
            clean=False
        u['complete']+=1
    print('geometry',dict(u['geometry']),'counts',dict(u['table']))
    print('transport',dict(u['transport']),'calibration',dict(u['cal']))
    print('bank totals', dict(counters))
    print('T11 x D11 both kept',dict(u['signs']))
    for key,v in sorted(u['bands'].items()):
        print('mode arm parity',*key,'first fail absent hit pairs',
              *[v[k] for k in ('first','failed','absent','pair','planned')])
    ranking(u)
    ticks=u['times']
    print('intervals',dict(u['intervals']),'dt ms',min(ticks,default=None),max(ticks,default=None))
    dif=centers(u['all'])
    v=u['votes']
    print('overall',len(u['all']),dif,'votes',dict(v))
    intact=(clean and control and u['complete']==trials and
            u['transport']==Counter(valid=total*2,slots=total) and
            u['probes']==Counter({(sf,p):trials for sf in (0,5) for p in (0,20)}))
    print('coverage',clean,'controls',control,'intact',intact)
    if shadow:
        passed=intact and counters['cmp']==total*1800 and counters['bad']==0
        print('shadow',passed)
    elif hold:
        passed=intact and u['held']['passed']==4
        print('hold totals',dict(u['held']),'continued',passed)
    else:
        a,b=u['arms']
        balance=len(u['bands'])==8 and all(x['planned']==44 for x in u['bands'].values())
        quality=len(dif)==6 and all(gain(dif)[-2:]) and v['quality']>=5
        passed=(intact and balance and quality and u['intervals']==Counter({2:760})
                and v['pairs']>=5 and b['pair']-a['pair']>=18)
        print('balance',balance,'quality',quality,'pair gain',b['pair']-a['pair'],'selected',passed)
    return passed


def audit(path, kind):
    """Un control fallido bloquea la activacion y un cruce fallido bloquea HOLD."""
    parents={'spanhold':'span','span':'spancheck'}
    if kind in parents:
        prior=parents[kind]
        with redirect_stdout(io.StringIO()):
            before=audit(path.with_name(prior+'.json'),prior)
        require(before, 'preceding gate failed: '+prior)
    return inspect(path,kind)


if __name__=='__main__':
    path=Path(sys.argv[1])
    sys.exit(0 if audit(path,path.stem) else 2)
