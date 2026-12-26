"""Tabulate all restarts. Use the 240 MHz receiver clock, not the host clock."""
from audit_dual import verify,Path,json
def table():
    rows=['| Serie | Reinicio | Capturas | Enlaces | Dos pasos | >40 ms | Min ms | Media ms | Max ms | Asignaciones | UPER | Pila libre B |',
          '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for k in ('pair','a','b','wrap','check'):
        p=Path('dual_'+k+'.json')
        r=verify(p)
        print(k,r)
        for s in json.loads(p.read_text())['sessions']:
            if s['status']!='complete':
                rows.append('| '+k+' | '+str(s['index'])+' | '+s['status']+' |'+' - |'*9)
                continue
            u=s['dual']
            dt=['%.8f'%(v/240000) for v in (u['min'],u['total']/u['count'],u['max'])] if u['count'] else ['-']*3
            line=[k+s.get('arm',''),s['index'],s['si']['si_cap'],u['count'],u['two'],u['above'],*dt,s['si']['grants'],s['full']['status0'],u['stack']]
            rows.append('| '+' | '.join(map(str,line))+' |')
    return '\n'.join(rows)+'\n'
if __name__=='__main__':print(table())
