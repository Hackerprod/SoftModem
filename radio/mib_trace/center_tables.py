"""Summarize nominal bins without dropping missed opportunities."""
import json,statistics
from itertools import groupby
from pathlib import Path

def summarize(s,arm,b):
    t=[r for r in s['trace'] if r['arm']==arm]
    assert len(t)==366
    hits=[int(bool(r['confirmed']&b)) for r in t]
    runs=[(v,len(list(g))) for v,g in groupby(hits)]
    def bins(i):
        return sum(any(hits[k:k+2]) for k in range(i,i+360,2))
    def count(key,bit):
        return sum(bool(r[key]&bit) for r in t)
    rec=[n for v,n in runs[1:-1] if not v]
    last=max((i for i,v in enumerate(hits) if v),default=None)
    return [s['order'],'AB'[arm],('Inicial' if b==2 else 'Medida'),sum(r['stage']==4 for r in t),
            count('confirmed',b//2),'/'.join(str(count(x,b)) for x in ('try','crc','valid','confirmed')),
            bins(0),bins(4),''.join(map(str,hits[360:])),last if last is not None else '-',
            max((n for v,n in runs if not v), default=0),len(rec),max(rec,default=0)]

def table(name):
    data=json.loads(Path(name+'_live.json').read_text())
    print('| Orden | Ventana | Frecuencia | SSS | Conf. directa | Proyección I/C/V/F | Frío | Estable | 360–365 | Última k | Hueco | Retornos | Mayor recuperado |')
    print('|'+'---|'*13)
    for s in data['sessions']:
        for a in (0,1):
            for b in ([2,8] if name=='residual' else [2]):
                print('| '+' | '.join(map(str,summarize(s,a,b)))+' |')
    print()

if __name__=='__main__':
    for n in ['center','residual']:
        table(n)

