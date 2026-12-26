"""Audit the interleaved windows, keeping failed acquisition separate from tracking."""
import json
import re
import sys
from pathlib import Path
from statistics import median

def rows(out,tag):
    """Parse intact serial records. Never reconstruct a damaged measurement."""
    for line in out.splitlines():
        if line.startswith(tag+' '):
            yield dict(re.findall(r'(\w+)=(\S+)',line))

def strict(r):
    return (int(r['confirmed'])==1 and int(r['coherent'])>0 and int(r['inter'])>0
            and int(r['crc'])>=int(r['valid'])>=2 and int(r['errors'])==int(r['neg'])==0
            and int(r['rb']) in (6,15,25,50,75,100) and int(r['ports']) in (1,2,4))

def audit(t):
    # A serial read boundary split one tag in the first extended trace.
    # Only join that literal tag. Never fill missing fields or change values.
    out=t['out'].replace('P\r\nROBE ', 'PROBE ').replace('P\nROBE ', 'PROBE ')
    assert '\0' not in out, 'Corrupt serial record'
    long='lte_long' in t['cmd']
    result='lte_long segment=1 result=0' if long else 'lte_adapt result=0'
    assert not t['exit'] and 'END errors=0' in out and result in out
    assert not any(k in out for k in ('LATE ','DROP '))
    p=next(rows(out,'PAIR'))
    if p['acquired']=='0':
        return None
    refs=list(rows(out,'REF'))
    windows=list(rows(out,'WINDOW'))
    arms=list(rows(out,'ARM'))
    buffers=list(rows(out,'BUF'))
    stop=180 if long else 70
    if long:
        segments=out.split('SEGMENT ')[1:]
        assert len(segments)==3 and out.count('PAIR acquired=1')==1
        for i,part in enumerate(segments,1):
            assert part.startswith(str(i)) and f'lte_long segment={i} result=0' in part
            assert 'CODIGO 0' in part and 'END errors=0' in part
            assert int(next(rows(part,'END'))['stack'])>0
            assert [len(list(rows(part,k))) for k in ('REF','WINDOW','BUF','ARM')]==[24,12,96,48]
    assert [int(w['sec']) for w in windows]==list(range(5,stop+1,5))
    assert len(arms)==4*len(windows) and len(buffers)==8*len(windows)
    gap=int(t['cmd'].split()[-1])
    expected=[x for x in range(1,stop+1) if x%5 in (1,3)]
    assert [int(x['sec']) for x in refs]==expected
    assert all((x['status']=='withheld')==bool(gap and 21<=int(x['sec'])<41) for x in refs)
    assert all(int(x['errors'])==int(x['neg'])==0 for x in arms)
    values={}
    for w in windows:
        sec=w['sec']
        subset=[b for b in buffers if b['sec']==sec]
        frames=[int(b['frame']) for b in subset]
        assert len(frames)==len(set(frames))==8 and frames==sorted(frames)
        assert all(int(sec)*100<=f<(int(sec)+1)*100 for f in frames)
        for a in ('0','1'):
            side=[b for b in subset if b['cap']==a]
            assert len(side)==4
            for h in ('0','1'):
                r,=[r for r in arms if (r['sec'],r['cap'],r['pred'])==(sec,a,h)]
                flags=[int(b['valid'].split('/')[int(h)]) for b in side]
                assert flags.count(1)==int(r['valid']) and flags.count(-1)==int(r['reject'])
                assert int(r['dec'])+int(r['reject'])==4
                if a==h:
                    values[int(sec),int(a)]=(int(r['valid']),int(strict(r)))
    both=[b['valid'] for b in buffers if '-' not in b['valid']]
    valid=[r for r in refs if r['status']=='ok']
    # Compare prediction errors before the update, on the same accepted references.
    # This describes accepted probes only. Weak acceptance depends on innovation.
    strong=[r for r in valid if r.get('quality')=='2']
    def errors(group):
        if not group:
            return None
        seed=int(p['ppb'])
        return [round(median(abs(float(r['phase'])-float(r['age'])*seed/1000)
                             for r in group),4),
                round(median(abs(float(r['error'])) for r in group),4)]
    weak=[r for r in valid if r.get('quality')=='1']
    for r in weak:
        assert [p['quality'] for p in rows(out,'PROBE') if p['sec']==r['sec']]==['1','1']
        assert abs(float(r['error']))<=2
    stats={'frozen':[],'adaptive':[]}
    for i,key in enumerate(stats):
        counts=[values[sec,i] for sec in range(5,stop+1,5)]
        stats[key]=[sum(x[0] for x in counts),sum(x[1] for x in counts),
                    ''.join(str(x[0]) for x in counts),[5*(j+1) for j,x in enumerate(counts) if x[1]]]
    return dict(**stats,strong_median_us=errors(strong),
                overlap=[len(both),both.count('1/0'),both.count('0/1')],
                ref=len(valid),weak=len(weak),withheld=sum(r['status']=='withheld' for r in refs),
                final_ppb=windows[-1]['ppb'],max_age=max(int(w['age']) for w in windows),
                median_error_us=median(abs(float(r['error'])) for r in valid) if valid else None)

if __name__=='__main__':
    for filename in sys.argv[1:] or ['adaptive_trials.json']:
        for i,t in enumerate(json.loads(Path(filename).read_text())['tests'],1):
            print(i,t['cmd'],audit(t))
