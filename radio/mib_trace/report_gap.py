"""Summarize the two paired SIB1 experiments without exporting any fields."""
from pathlib import Path
from collections import Counter
import json, statistics
from audit_gap import audit
from contextlib import redirect_stdout
from io import StringIO

def report():
    rows=['| Serie | Reinicio | s | Intentos | CFI inferido 1 | Asignaciones | UPER 1-4 | UPER 5-8 | Agotados | Con recorte 1-4 / 5-8 / agotado |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|---|']
    for base in ('gap','gap8'):
        for suffix in ('a','b'):
            stem=base+'_'+suffix
            path=Path(stem+'.json')
            with redirect_stdout(StringIO()):
                audit(path,base+'.bin')
            z=Counter()
            times=[]
            for s in json.loads(path.read_text())['sessions']:
                g=s['gap']
                v=s['si']
                z.update(g)
                times.append(s['seconds'])
                late=g.get('ur','-')
                clip=' / '.join(str(g.get(k,'-')) for k in ('cb','cr','cx'))
                early=g.get('ub',s['full']['status0'])
                rows.append(f"| {stem} | {s['index']} | {s['seconds']} | {v['si_attempts']} | {s['hyp']['inferred1']} | {v['grants']} | {early} | {late} | {g['x']} | {clip} |")
            print(stem,statistics.median(times),min(times),max(times),[z['i'+str(i)] for i in range(1,9)])
    return '\n'.join(rows)+'\n'

if __name__=='__main__':
    print(report())
