"""Regenerate tables from all complete series; preserve zero-opportunity resets."""
from audit_batch import compare
from audit_cost import audit,Path,json,Counter

def tables():
    data=[]
    summary=[]
    for name in ('cost_a','cost_b','batch_a','batch_b','batch_only_a'):
        p=Path(name+'.json')
        z,rows,_,_=audit(p)
        assert len(rows)==9
        if name.startswith('batch'):
            _,b,r,ok=compare(p)
            if name!='batch_only_a':assert ok
        for s,row in zip(json.loads(p.read_text())['sessions'],rows):
            t=s['grid']
            d=s.get('batch',{})
            old=d.get('old',t['mask'])
            new=d.get('new',0)
            n=s['si']['si_attempts']
            def ms(value):
                return round(value/(1000*t['mhz']*n),3) if n and value else '-'
            data.append(row[:9]+[row[10],ms(old),ms(new),ms(t['work'])])
        summary.append([name,z['attempts'],z['g'],z['accepted'],z['x'],z['h24'],z['h46'],z['h68'],z['cx'],z['skips'],z['links']])
    def table(keys,lines):
        return '| '+' | '.join(keys)+' |\n|'+'---|'*len(keys)+'\n'+''.join('| '+' | '.join(map(str,line))+' |\n' for line in lines)
    return table('Serie Intentos Asignaciones UPER Agotados Altos24 Altos46 Altos68 Recortados Saltos Enlaces'.split(),summary)+'\n'+table('Serie Reinicio Programadas Saltos Asignaciones Tempranos Rescates Agotados Corte4 Perdidos Original_ms Compartida_ms Trabajo_ms'.split(),data)

if __name__=='__main__': print(tables())
