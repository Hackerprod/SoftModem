# SPDX-License-Identifier: AGPL-3.0-or-later
"""Summarize within-observation quality and uncombined first attempts separately."""
from pathlib import Path
from statistics import median
import hashlib
import importlib
import json
import sys

def profile(path):
    """Compare the paired sign, dispersion and held-out pilot evidence without imputing misses."""
    data = json.loads(path.read_text())
    stem = path.stem
    host = importlib.import_module(('probe' if stem=='sfprobe' else stem)+'_host')
    host.configure()
    if data['sha256'].lower()!=hashlib.sha256(path.with_suffix('.bin').read_bytes()).hexdigest() or data['order']!=host.ORDER:
        raise ValueError('image or schedule')
    overall=[]
    first={(b,h):[] for b in range(2) for h in range(2)}
    for ix,s in enumerate(data['sessions']):
        if s['status']!='complete':
            print('incomplete',ix+1)
            continue
        host.validate(s,ix)
        for i in range(8,len(s['ph'])):
            if not s['join'][i]['trust']:
                continue
            q,m=s['qual'][i],s['smt'][i]
            pair=[]
            for b,r in enumerate((q,m)):
                v=[r[k] for k in ('d0','d1','t01')]
                if 'rep' in s:
                    z=s['rep'][i]
                    if z['err']:
                        print('diagnostic missing',ix+1,i,z['err'])
                        continue
                    tag='ab'[b]
                    v.extend((z['r'+tag],z['e'+tag],z['d'+tag]/(z['n']-z['z'+tag])))
                pair.append(v)
            if len(pair)!=2:
                continue
            overall.append(pair)
            if i%2==0:
                if s['join'][i]['used']:
                    raise ValueError('unexpected first combination')
                b=m['b']
                first[b,s['join'][i]['accepted']].append(pair[b]+[q['f23']])
    print(path,'paired',len(overall),'order d0 d1 t01 optional rho energy disagreement')
    if not overall:
        return
    for arm in (0,1):
        print(arm,[median(c) for c in zip(*(p[arm] for p in overall))])
    differences=[[y-x for x,y in zip(a,b)] for a,b in overall]
    direction=[-1,-1,1,1,-1,-1]
    print('medians B-A',[median(c) for c in zip(*differences)])
    print('improved',[sum(d*f>0 for d in c) for c,f in zip(zip(*differences),direction)])
    for left in range(0,len(differences[0]),3):
        print('joint',left,sum(all(d[k]*direction[k]>0 for k in range(left,left+3)) for d in differences))
    for label,group in first.items():
        print('arm, hit',label,len(group),'medians ending with raw F23',[median(c) for c in zip(*group)])

if __name__=='__main__':
    for name in sys.argv[1:]:
        profile(Path(name))
