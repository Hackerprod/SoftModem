"""Audit passive, same-buffer carrier and sampling clock trials."""
from pathlib import Path
from statistics import median
import sys
from analyze_adapt import strict,rows

NAMES=('fixed','loop','median','reverse','joint','cascade','prefix')

def audit(out):
    """Refuse incomplete trials. Count lost acquisitions independently."""
    assert '\0' not in out and 'END errors=0' in out and 'CODIGO 0' in out
    start,=list(rows(out,'PAIR'))
    assert 'DROP ' not in out and 'LATE ' not in out
    if start['acquired']=='0':
        assert 'WINDOW ' not in out and 'lte_joint segment=1 result=0' in out
        return None
    segments=out.split('SEGMENT ')[1:]
    assert len(segments)==3
    for i,part in enumerate(segments,1):
        assert part.startswith(str(i)) and f'lte_joint segment={i} result=0' in part
        assert 'CODIGO 0' in part and 'END errors=0' in part and int(next(rows(part,'END'))['stack'])>0
        assert [len(list(rows(part,k))) for k in ('REF','FILTER','WINDOW','BUF','ARM')]==[24,12,12,48,84]
    refs=list(rows(out,'REF'))
    assert [int(r['sec']) for r in refs]==[s for s in range(1,181) if s%5 in (1,3)]
    updates=list(rows(out,'CFO'))
    assert [r['sec'] for r in updates]==[r['sec'] for r in refs if r['status']=='ok']
    accepted=[r for r in updates if r['kept']=='1']
    assert all(abs(float(r['hz']))<=7500 for r in accepted)
    samples=list(rows(out,'BUF'))
    states=list(rows(out,'FILTER'))
    branches=list(rows(out,'ARM'))
    assert [int(r['sec']) for r in states]==list(range(5,181,5))
    results={name:{'valid':0,'reject':0,'confirmed':[],'exclusive':0,'lost':0} for name in NAMES}
    order=[]
    for state in states:
        sec=int(state['sec'])
        assert int(state['count'])==sum(int(r['sec'])<sec for r in accepted)
        buffers=[b for b in samples if int(b['sec'])==sec]
        frames=[int(b['frame']) for b in buffers]
        assert len(set(frames))==len(frames)==4 and frames==sorted(frames)
        assert all(sec*100<=f<(sec+1)*100 for f in frames)
        for j,b in enumerate(buffers):
            assert int(b['order'])==(j+4*(sec//5-1))%7
            cp=b['cp'].split('/')
            assert len(cp)==7 and len({cp[i] for i in (0,1,2,3,5)})==1
            assert len(b['valid'])==7 and set(b['valid'])<=set('01x-')
            assert (b['valid'][6]=='-')==(b['used']=='0')
            if b['used']=='1': assert cp[6]==cp[0]
            order.append(b['valid'])
        for i,name in enumerate(NAMES):
            r,=[b for b in branches if int(b['sec'])==sec and int(b['id'])==i]
            flags=[b['valid'][i] for b in buffers]
            assert flags.count('1')==int(r['valid']) and flags.count('x')==int(r['reject'])
            assert int(r['dec'])+int(r['reject'])+flags.count('-')==4
            assert int(r['neg'])==int(r['errors'])==0
            d=results[name]
            d['valid']+=int(r['valid'])
            d['reject']+=int(r['reject'])
            if strict(r):
                d['confirmed'].append(sec)
    for i,name in enumerate(NAMES):
        d=results[name]
        d['exclusive']=sum(s[i]=='1' and s[0]=='0' for s in order)
        d['lost']=sum(s[i]=='0' and s[0]=='1' for s in order)
    return dict(results=results,updates=len(accepted),skipped=len(updates)-len(accepted),
                bad_payloads=sum(int(r['crc'])-int(r['valid']) for r in branches),
                prefix_used=sum(int(p['used']) for p in samples),
                prefix_confident=sum(float(p['rho2'])>=0.36 for p in samples),
                median_hz=median(float(r['hz']) for r in accepted) if accepted else None,
                final=states[-1],timing_wins=sum(s[4]=='1' and s[2]=='0' for s in order),
                timing_losses=sum(s[4]=='0' and s[2]=='1' for s in order))

if __name__=='__main__':
    for arg in sys.argv[1:]:
        result=audit(Path(arg).read_text(encoding='utf-8-sig'))
        print(arg)
        if result is None:
            print('No acquisition')
            continue
        for name,r in result.pop('results').items():
            print(name,r['valid'],len(r['confirmed']),r['confirmed'][-1:],r['exclusive'],r['lost'],r['reject'])
        print(result)
