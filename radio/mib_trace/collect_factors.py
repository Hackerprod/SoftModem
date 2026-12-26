"""Collect numeric board outcomes for the impairment matrix, no sample payloads."""
import hashlib,json,sys,time
from pathlib import Path
import serial
FIELDS='cond id stage peak_start measured_mhz tried raw match errors fstd r0 r3 changed outside sat clip delta2 base2 checksum f0 f3'.split()

def run(port,image,output):
    path=Path(output)
    data={'sha256':hashlib.sha256(Path(image).read_bytes()).hexdigest(),'rows':[]}
    with path.open('x') as f:json.dump(data,f)
    try:
        with serial.Serial(port,115200,timeout=2) as s:
            s.dtr=False
            s.rts=True
            time.sleep(.3)
            s.reset_input_buffer()
            s.rts=False
            start=time.monotonic()
            while time.monotonic()-start<300:
                line=s.readline().strip()
                if line==b'READY cases=30 conditions=27 rows=810':
                    assert 'ready' not in data
                    data['ready']=True
                if line.startswith(b'FACT '):
                    assert data.get('ready')
                    values=list(map(int,line.split()[1:]))
                    assert len(values)==len(FIELDS),len(values)
                    data['rows'].append(dict(zip(FIELDS,values)))
                    if len(data['rows'])%90==0:
                        path.write_text(json.dumps(data))
                if line.startswith(b'DONE rows=810 stack_min='):
                    data.update(stack_min=int(line.split(b'=')[-1]),seconds=round(time.monotonic()-start,3))
                    assert len(data['rows'])==810
                    print('DONE',len(data['rows']),data['seconds'],data['stack_min'])
                    return
                if line.startswith((b'Guru',b'ERR',b'assert',b'panic')): raise RuntimeError('device error')
            raise RuntimeError('missing completion')
    finally:
        path.write_text(json.dumps(data))
if __name__=='__main__': run(*sys.argv[1:])
