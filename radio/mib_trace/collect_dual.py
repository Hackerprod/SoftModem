"""Collect only the declared numeric counters, including failed starts."""
import collect_broadcast as cb
import hashlib, json, time, sys, serial, re
from pathlib import Path

KEYS=set("errors cmp length bits same block tail align nonzero extra ext mismatch matched0 matched1 conflict0 conflict1 bad0 bad1".split())
for field,n in [('t',11),('status',5),('d',9),('g',4)]:
    KEYS.update(f'{field}{j}' for j in range(n))
KEYS.update(f'p{i}{j}' for i in range(4) for j in range(4))
KEYS.update(f'w{a}{i}{j}' for a in range(2) for i in range(3) for j in range(9))

# Accept only the fixed transport diagnostic schema on the gap image.
GAP_KEYS=set("mode g pre turbo i1 i2 i3 i4 x u".split())|{k+j for k in "ax" for j in "eptszcnbr"}

GRID=set("links skips bad si mask work mhz".split())
COST=set("mode active cycles calls saved skip overhead cut4 cut6 stopped crc uper z24 l24 h24 z46 l46 h46 z68 l68 h68 unsupported".split())

def records(s,start):
    """Accumulate partial UART reads until the newline. Bound transient storage."""
    pending=bytearray()
    while time.monotonic()-start<90:
        chunk=s.read(max(1,min(2048,s.in_waiting)))
        pending.extend(chunk)
        while b'\n' in pending:
            line,_,pending=pending.partition(b'\n')
            yield bytes(line.strip())
        if len(pending)>4096:raise RuntimeError('oversized UART record')

def run(port, image, out, mode="pair"):
    if mode not in ('pair','a','b','wrap','check'):raise ValueError(mode)
    f=Path(out)
    data={'sha256':hashlib.sha256(Path(image).read_bytes()).hexdigest(),'sessions':[]}
    with f.open('x') as fp:json.dump(data,fp)
    with serial.Serial(port,115200,timeout=1) as s:
        # Keep all attempts in the predetermined order.
        order='NWWNWNNW' if mode=='check' else ('W'*3 if mode=='wrap' else 'N'*9)
        for i,arm in enumerate(order):
            row={'index':i+1,'status':'started','trace':[]}
            if mode=='check':row['arm']=arm
            data['sessions'].append(row)
            f.write_text(json.dumps(data))
            try:
                time.sleep(.6)
                s.dtr=False
                s.rts=True
                time.sleep(.2)
                s.reset_input_buffer()
                s.rts=False
                start=time.monotonic()
                while time.monotonic()-start<18:
                    line=s.readline().strip()
                    if line==b'CHECK ok=1' and time.monotonic()-start>.05:row['check']=True
                    if line.startswith(b'LAB '):row['lab']=cb.decode_counters(line,'LAB',{f't{k}' for k in range(11)})
                    if re.fullmatch(rb'ERR init=-?\d+',line):raise RuntimeError(line.decode())
                    if line==b'READY' and row.get('check'):break
                else:raise RuntimeError('boot failed')
                plan=2
                row['plan']=plan
                s.write((b'dualpair fast ' if mode=='pair' else b'fast wrap ' if arm=='W' else b'fast ')+b'mib 2165000 6 AB\n')
                for line in records(s,start):
                    if line.startswith((b'ERR',b'Guru',b'assert',b'READY',b'ESP-ROM')):raise RuntimeError('receiver event '+line.split()[0].decode('ascii',errors='ignore')[:7])
                    if line.startswith(b'TRACE '):row['trace'].append(cb.decode_counters(line,'TRACE',cb.TRACE))
                    for tag,keys in [('DUAL',set('pair jobs joins busy stack one two later count above min max total ready worst best'.split())),('SCHED',set('plan cp pss crs probes wait project pairs diff errors valid'.split())),('COST',COST),('GRID',GRID),('BATCH',set('only old new ab ba d5 d6 err fallback pos'.split()))]:
                        if line.startswith(tag.encode()+b' '):
                            if tag.lower() in row:raise ValueError('Unexpected duplicate timer')
                            row[tag.lower()]=cb.decode_counters(line,tag,keys)
                    if line.startswith(b'GAP '):
                        if 'gap' in row:raise ValueError('Unexpected duplicate GAP')
                        extra=set('i5 i6 i7 i8 cb cr cx ub ur'.split())
                        row['gap']=cb.decode_counters(line,'GAP',GAP_KEYS|extra)
                    if line.startswith(b'HYP '):
                        keys={'mode','present','uncertain'}|{f'h{j}' for j in range(10)}|{f'inferred{j}' for j in range(4)}
                        row['hyp']=cb.decode_counters(line,'HYP',keys)
                        if row['hyp']['mode']!=int(arm=='W'):raise RuntimeError('mode mismatch')
                    if line.startswith(b'MASK '):
                        keys={'confirmed'}|{f'm{i}_{j}' for i in range(2) for j in range(16)}
                        keys|={f'{k}{i}{j}' for k in 'ab' for i in range(5) for j in range(4)}
                        row['mask']=cb.decode_counters(line,'MASK',keys)
                    if line.startswith(b'FULL '):row['full']=cb.decode_counters(line,'FULL',KEYS)
                    if line.startswith(b'SI '):row['si']=cb.decode_counters(line,'SI',cb.SI_KEYS)
                    if line.startswith(b'MIB '):
                        row['mib']=cb.decode_counters(line,'MIB',cb.MIB)
                        if 'si' not in row or 'full' not in row or ('mask' in image and 'mask' not in row) or ('hyper' in image and ('mask' not in row or 'hyp' not in row)):raise RuntimeError('missing counters')
                        if 'dual' not in row or row['dual']['pair']!=int(mode=='pair') or 'batch' not in row or 'sched' not in row or row['sched']['plan']!=plan:raise RuntimeError('missing counters')
                        if not {'gap','hyp','mask','grid','cost'}<=row.keys():raise RuntimeError('missing counters')
                        row['status']='complete'
                        break
                else:raise RuntimeError('no result')
            except (RuntimeError,ValueError) as e:
                row['status']=str(e)
            row['seconds']=round(time.monotonic()-start,2)
            f.write_text(json.dumps(data,indent=1))
            print(i+1,row['status'],row.get('lab',''),row.get('full',{}).get('status0'),flush=True)
            if row['status']!='complete' and not row['status'].startswith(('Malformed','Unexpected','oversized UART','missing counters')):raise SystemExit(1)
if __name__=='__main__':run(*sys.argv[1:])

