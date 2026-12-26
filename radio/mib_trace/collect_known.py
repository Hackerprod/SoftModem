"""Record only the diagnostic UART schema from a deterministic board reset."""
import hashlib,json,re,sys,time
from pathlib import Path
import serial

fields='id ports seg kind cfo mode corr offset raw ok nprb phich_ext phich_res sfn decoded_ports fstd port deg degf r f'.split()

def run(port,image,output):
    target=Path(output)
    data=dict(sha256=hashlib.sha256(Path(image).read_bytes()).hexdigest(),rows=[])
    with target.open('x') as f: json.dump(data,f)
    try:
        with serial.Serial(port,115200,timeout=2) as s:
            s.dtr=False
            s.rts=True
            time.sleep(.3)
            s.reset_input_buffer()
            s.rts=False
            start=time.monotonic()
            while time.monotonic()-start<120:
                line=s.readline().strip()
                if line==b'READY cases=30 rows=600':
                    assert 'ready' not in data
                    data['ready']=True
                if line.startswith(b'KNOWN '):
                    assert data.get('ready')
                    pairs=line.decode('ascii').split()[1:]
                    d=dict(pair.split('=') for pair in pairs)
                    assert set(d)==set(fields) and len(pairs)==len(fields)
                    assert d['kind'] in ('valid','bad_crc') and d['mode'] in ('exact','zero','half','inverted')
                    data['rows'].append({k:v if k in ('kind','mode') else int(v) for k,v in d.items()})
                m=re.fullmatch(rb'DONE rows=600 stack_min=(\d+)',line)
                if m:
                    data.update(stack_min=int(m[1]),seconds=round(time.monotonic()-start,3))
                    assert len(data['rows'])==600
                    print('DONE',len(data['rows']),data['seconds'],data['stack_min'])
                    return
                if line.startswith((b'Guru',b'ERR',b'assert',b'panic')): raise RuntimeError('device error')
            raise RuntimeError('missing completion')
    finally:
        target.write_text(json.dumps(data,indent=1))
if __name__=='__main__': run(*sys.argv[1:])
