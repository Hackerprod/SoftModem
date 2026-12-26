"""Reproduce the scheduling comparison from counters, including all restarts."""
from audit_sched import evaluate,Counter,json,Path
from statistics import median

def report():
    lines=['| Serie | Reinicio | Modo | Pasos | Capturas | Saltos | Enlaces | Asignaciones | UPER | PSS ms | CRS ms | Trabajo ms |',
           '|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    merged={0:Counter(),2:Counter()}
    for kind in ['pair','a','b']:
        p=Path('sched_'+kind+'.json')
        by,ok=evaluate(p)
        print(kind,ok)
        for k,x in by.items():
            c=x['total']
            if k!=1:merged[k].update(c)
            print(k,[c[j] for j in 'resets attempts links skips g accepted bad'.split()],x['rate'],x['median'])
        if kind!='pair':
            print('reduction',100*(1-by[2]['rate']/by[0]['rate']))
        for s in json.loads(p.read_text())['sessions']:
            if s['status']!='complete':
                lines.append('| '+kind+' | '+str(s['index'])+' | '+s['status']+' |'+' - |'*9)
                continue
            q=s['sched']
            t=s['grid']
            v=s['si']
            n=v['si_attempts']
            def ms(a):
                return '%.3f'%(a/n/240000) if n and a else '-'
            row=[kind,s['index'],['original','par','rapida'][q['plan']],v['si_pairs'],v['si_cap'],t['skips'],t['links'],v['grants'],s['full']['status0'],ms(q['pss']),ms(q['crs']),ms(t['work'])]
            lines.append('| '+' | '.join(map(str,row))+' |')
    for k,c in merged.items():
        print(k,dict(c))
        print('ms',{j:round(c[j]/c['attempts']/240000,4) for j in 'project wait cp pss crs work'.split()})
        print('skips/transition, nominal ms, Hz',c['skips']/c['links'],20*(1+c['skips']/c['links']),50*c['links']/(c['links']+c['skips']))
    return '\n'.join(lines)+'\n'

if __name__=='__main__':print(report())
