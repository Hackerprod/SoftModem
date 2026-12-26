"""Freeze independent PBCH soft-symbol cases before executing the decoder."""
import binascii
from datetime import datetime, timezone
from functools import lru_cache
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
BANDWIDTH=(6,15,25,50,75,100)
MASKS={1:0,2:65535,4:21845}
# Tap ages start at the current bit, then walk backward around the word.
TAPS=((0,2,3,5,6),(0,1,2,3,6),(0,1,2,4,6))
FIELDS=("raw","ok","nprb","phich_ext","phich_res","sfn","ports","usable")


@lru_cache(maxsize=504)
def gold(pci):
    """Generate one bit per step, skipping the first 1600 positions."""
    x=[1]+[0]*30
    y=[(pci>>i)&1 for i in range(31)]
    for i in range(1600+1920):
        x.append(x[i]^x[i+3])
        y.append(y[i]^y[i+1]^y[i+2]^y[i+3])
    return [a^b for a,b in zip(x[1600:3520],y[1600:3520])]


def encode(payload,ports,seg,pci,flip):
    """Produce 480 ideal real soft inputs. Preserve a bad CRC through coding."""
    crc=binascii.crc_hqx(payload,0)^MASKS[ports]
    if flip is not None:
        crc ^= 1<<flip
    bits=[int(b) for b in f"{int.from_bytes(payload,'big'):024b}{crc:016b}"]
    serial=[]
    for taps in TAPS:
        stream=[sum(bits[(i-t)%40] for t in taps)%2 for i in range(40)]
        matrix=[None]*24+stream
        for col in range(32):
            index=int(f"{col:05b}"[::-1],2)^1
            serial.extend(x for x in matrix[index::32] if x is not None)
    if len(serial)!=120:
        raise ValueError("Interleaver length")
    scramble=gold(pci)[seg*480:(seg+1)*480]
    return "".join("-" if x^y else "+" for x,y in zip(serial*4,scramble))


def cases():
    """One fixed full factorial with matched negatives and policy controls."""
    for i,(code,seg,ports,ext,res) in enumerate(product(range(8),range(4),MASKS,range(2),range(4))):
        pci=(i*73)%504
        high=(i*53+17)%256
        if code==1 and ext==res==0:
            high=0
        if code==5 and ext==1 and res==3:
            high=255
        if code==0 and ext==res==high==0:
            high=1
        fields=f"{code:03b}{ext}{res:02b}{high:08b}"+"0"*10
        payload=int(fields,2).to_bytes(3,"big")
        groups=("valid","wrong_pci","bad_crc") if code<6 else ("reserved",)
        for kind in groups:
            flip=i%16 if kind=="bad_crc" else None
            decoder=(pci+1)%504 if kind=="wrong_pci" else pci
            ok=kind in ("valid","reserved")
            expected=(1,1,BANDWIDTH[code] if code<6 else -1,ext,res,4*high+seg,ports,int(code<6)) if ok else (0,)*8
            yield dict(kind=kind,segment=seg,ports=ports,payload=payload.hex(),pci=pci,
                       decoder=decoder,crc_flip=flip,expected=dict(zip(FIELDS,expected)),
                       soft=encode(payload,ports,seg,pci,flip))
    for seg,ports in product(range(4),MASKS):
        pci=(seg*101+ports)%504
        yield dict(kind="zero_payload",segment=seg,ports=ports,payload="000000",pci=pci,
                   decoder=pci,crc_flip=None,expected=dict.fromkeys(FIELDS,0),
                   soft=encode(bytes(3),ports,seg,pci,None))
    for pci in (0,1,349,503):
        yield dict(kind="silence",pci=pci,decoder=pci,segment=None,payload=None,ports=None,
                   crc_flip=None,expected=dict.fromkeys(FIELDS,0),soft="0"*480)


if __name__=="__main__":
    rows=list(cases())
    for i,row in enumerate(rows):
        row["index"]=i
    data="".join(json.dumps(row,sort_keys=True)+"\n" for row in rows).encode("ascii")
    protocol=dict(created_utc=datetime.now(timezone.utc).isoformat(),count=len(rows),
                  vectors_sha256=sha256(data).hexdigest(),generator_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                  convention="480 ideal symbols +1/-1 or 0. First raw success wins. Compare all MIB fields and usable. No retuning.",
                  valid="6 widths x 4 segments x 3 port configurations x 8 PHICH combinations",
                  negative="Wrong PCI and pre-encoding CRC bit flip per valid case, reserved codes 6/7, zero payload and silence.")
    with (HERE/"vectors.jsonl").open("xb") as out:
        out.write(data)
    with (HERE/"protocol.json").open("x",encoding="ascii") as out:
        json.dump(protocol,out,indent=2)
    print(protocol)
