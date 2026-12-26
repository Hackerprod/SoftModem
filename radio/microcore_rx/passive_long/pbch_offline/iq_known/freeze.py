"""Seal twelve synthetic public symbol fixtures. Never regenerate on measurement."""
import json, sys
from datetime import datetime,timezone
from pathlib import Path
from itertools import product
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from vectors import encode,gold,FIELDS
from run import digest,require


def synth(kind,ports,seg,hz):
    """Evaluate the Fourier series on the 16 MHz grid using a 3200-point period."""
    pci=173
    payload=((3<<21)|(1<<20)|(2<<18)|(137<<10)).to_bytes(3,"big")
    bits=encode(payload,ports,seg,pci,5 if kind=="bad_crc" else None)
    signs=np.array([1 if b=="+" else -1 for b in bits])
    data=(signs[::2]+1j*signs[1::2])/np.sqrt(2)
    h,g=1+0j,(0.5j if ports==2 else 0j)
    crs=1-2*np.array(gold(1024*15*(2*pci+1)+2*pci+1)[120:320])
    pilots=(crs[::2]+1j*crs[1::2])/np.sqrt(2)
    iq=np.zeros(13000,complex)
    pointer=0
    edge=7680
    for l in range(7,11):
        grid=np.zeros(600,complex)
        if l==7 and kind!="silence":
            grid[pci%6::6]=h*pilots
            grid[(pci+3)%6::6]=g*pilots
        keys=[k for k in range(264,336) if l>8 or k%3!=pci%3]
        for a,b in zip(keys[::2],keys[1::2]):
            x,y=data[pointer:pointer+2]
            pointer+=2
            if kind in ("valid","bad_crc"):
                grid[a]=h*x-g*y.conjugate()
                grid[b]=h*y+g*x.conjugate()
        useful=edge+(80 if l==7 else 72)
        t=np.arange((edge*25+23)//24,((useful+1024)*25+23)//24)
        k=np.r_[-300:0,1:301]
        spectrum=np.zeros(3200,complex)
        spectrum[k]=grid*np.exp(-2j*np.pi*k*useful/1024)
        iq[t]=np.fft.ifft(spectrum)[3*t%3200]*3200*6
        edge=useful+1024
    iq*=np.exp(2j*np.pi*hz*np.arange(len(iq))/16e6)
    a,b=[np.rint(x).astype(np.int32) for x in (iq.real,iq.imag)]
    peak=int(max(abs(a).max(),abs(b).max()))
    require(peak<=511 and pointer==240,"ADC overflow or layout")
    packed=(((a&1023)<<10)|(b&1023)).astype("<u4").tobytes()
    expected=(1,1,50,1,2,548+seg,ports,1) if kind=="valid" else (0,)*8
    return packed,dict(kind=kind,ports=ports,segment=seg,cfo=hz,pci=pci,peak=peak,
                       expected=dict(zip(FIELDS,expected)),sha256=digest(packed))


if __name__=="__main__":
    specs=[("valid",*p) for p in product([1,2],[0,3],[0,1875])]
    specs+=[("bad_crc",1,0,0),("bad_crc",2,3,1875),("silence",1,0,0),("pilots",2,0,1875)]
    blocks,rows=zip(*(synth(*spec) for spec in specs))
    data=b"".join(blocks)
    protocol=dict(utc=datetime.now(timezone.utc).isoformat(),numpy=np.__version__,
        samples=13000,sha256=digest(data),generator=digest(Path(__file__).read_bytes()),
        encoder=digest((HERE.parent/"vectors.py").read_bytes()),cases=rows,
        tolerances=dict(time=[0.02,1e-4],bins=[0.30,1e-4],crs=[1e-6,1e-6],
                        channel=[0.30,1e-4],interpolated=[0.30,1e-4],soft=[0.001,1e-4]),
        rule="Finite, abs(delta)<=abs_tol+rel_tol*abs(reference). Exact RE and all expected fields in C and reference, first acceptance identical. Any unexpected raw acceptance fails. Record all four path differences and ties separately. Smallest maximizing word before CRC.")
    with (HERE/"iq.bin").open("xb") as f:
        f.write(data)
    with (HERE/"protocol.json").open("x") as f:
        json.dump(protocol,f,indent=2)
    print(protocol["sha256"],[r["peak"] for r in rows])
