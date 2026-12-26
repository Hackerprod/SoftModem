"""Verify clean inputs, pairing energy and integrity of all synthetic outputs."""
from pathlib import Path
import json,sys
from gen_joint_known import generate,bank
from itertools import product
import numpy as np

def fnv(words):
    h=2166136261
    for v in words:h=((h^int(v))*16777619)&0xffffffff
    return h

def main(path):
    rows=json.loads(Path(path).read_text())['rows']
    image=Path('factors.bin').read_bytes()
    specs=product(bank.CONFIGS,('valid','bad_crc'),bank.FREQUENCIES)
    for i,((p,s),kind,cfo) in enumerate(specs):
        words,_=generate(p,s,kind,cfo)
        assert fnv(words)==rows[i]['checksum'] and words.tobytes() in image
        z=words.astype(np.int64)
        power=(((z>>10)+512)%1024-512)**2+((z+512)%1024-512)**2
        for r in rows[i::30]:
            c=r['cond']
            interval=slice(None) if c<7 else (slice(25,8025) if c%2 else slice(8025,None))
            assert r['base2']==int(power[interval].sum()) and not r['outside']
            assert bool(r['changed'])==bool(r['delta2'])
            if not r['changed']:assert r['checksum']==rows[i]['checksum']
            if c>=7 and c%2 and kind=='bad_crc':
                valid=rows[30*c+i-5]
                assert all(r[k]==valid[k] for k in ('changed','delta2','base2','sat','clip'))
    print('PASS clean hashes, flash inputs, region energies and sync pairing')
if __name__=='__main__':main(sys.argv[1])
