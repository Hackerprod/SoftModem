"""Offline srsRAN SSS generator control. No PBCH, RF, serial or network."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
CHECKOUT=HERE.parents[1]/".temp/srsRAN_4G"
SOURCE="lib/src/phy/sync/gen_sss.c"
FUNCTIONS=("generate_zsc_tilde","generate_m0m1","generate_s","generate_c","generate_z","srsran_sss_generate")
PREAMBLE=r"""
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define SRSRAN_SSS_N 31
#define bzero(p,n) memset((p),0,(n))
"""
MAIN=r"""
int main(void)
{
    for (uint32_t pci=0;pci<504;pci++) {
        float samples[2][62]={{0}};
        srsran_sss_generate(samples[0],samples[1],pci);
        for (int half=0;half<2;half++) {
            printf("%u %d ",(unsigned)pci,5*half);
            for (int k=0;k<62;k++) {
                float v=samples[half][k];
                if (v!=1.0f && v!=-1.0f) return 2;
                putchar(v>0?'0':'1');
            }
            putchar('\n');
        }
    }
    return 0;
}
"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    """Read only local metadata. Disable lazy fetch on the partial checkout."""
    env=dict(os.environ,GIT_OPTIONAL_LOCKS="0",GIT_NO_LAZY_FETCH="1",GIT_ALLOW_PROTOCOL="file")
    return subprocess.check_output(["git","-C",str(CHECKOUT),*args],env=env,text=True).strip()


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def extract(src):
    """Copy only the six functions verbatim, adapting headers outside their bodies."""
    chunks=[]
    for name in FUNCTIONS:
        marker="void "+name+"("
        require(src.count(marker)==1,name)
        begin=src.index(marker)
        end=src.index("\n}",begin)+2
        chunks.append(src[begin:end])
    return src[:src.index("#include")]+PREAMBLE+"\n\n".join(chunks)+MAIN


def lfsr(taps):
    """Five-bit shift register, oldest bit at the low end."""
    state=16
    bits=[]
    for _ in range(31):
        bits.append(state&1)
        state=(state>>1)|(((state&taps).bit_count()&1)<<4)
    require(state==16,"Register period")
    return bits


def reference():
    """Independent binary XOR construction using diagonal enumeration of m pairs."""
    s,c,z=[lfsr(mask) for mask in (0b00101,0b01001,0b10111)]
    pairs=[(i,i+d) for d in range(1,31) for i in range(31-d)]
    lookup={}
    for pci in range(504):
        group,root=divmod(pci,3)
        left,right=pairs[group]
        for sf,a,b in ((0,left,right),(5,right,left)):
            seq=[]
            for n in range(31):
                seq.extend((s[(n+a)%31]^c[(n+root)%31],
                            s[(n+b)%31]^c[(n+root+3)%31]^z[(n+(a&7))%31]))
            lookup[pci,sf]="".join(map(str,seq))
    return lookup


def run():
    """Compile a temporary host harness and compare every chip and negative."""
    source=(CHECKOUT/SOURCE).read_bytes()
    revision=git("rev-parse","HEAD")
    blob=git("ls-tree",revision,"--",SOURCE).split()[2]
    normalized=source.replace(b"\r\n",b"\n")
    actual=hashlib.sha1(b"blob "+str(len(normalized)).encode()+b"\0"+normalized).hexdigest()
    require(blob==actual,"Checkout differs from committed source")
    harness=extract(normalized.decode("utf-8")).encode("utf-8")
    compiler=shutil.which("cl")
    require(compiler,"Run in an MSVC developer prompt")
    flags=["/nologo","/std:c11","/Od","/W4","generator.c","/Fe:generator.exe"]
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        (folder/"generator.c").write_bytes(harness)
        subprocess.run([compiler,*flags],cwd=folder,stdout=subprocess.PIPE,check=True)
        lines=subprocess.check_output([str(folder/"generator.exe")],cwd=folder,text=True)
    lookup=reference()
    index={v:k for k,v in lookup.items()}
    require(len(index)==1008,"Nonunique reference")
    seen=set()
    rejected=Counter()
    for line in lines.splitlines():
        p,f,seq=line.split()
        pci,sf=int(p),int(f)
        key=pci,sf
        require(key not in seen and index.get(seq)==key,f"SSS mismatch {key}")
        seen.add(key)
        flipped=str(1-int(seq[0]))+seq[1:]
        checks=dict(wrong_sf=seq!=lookup[pci,5-sf],
                    wrong_root=seq!=lookup[pci-pci%3+(pci+1)%3,sf],
                    wrong_group=seq!=lookup[(pci+3)%504,sf],
                    chip_flip=flipped not in index,
                    inverted="".join(str(1-int(x)) for x in seq) not in index)
        for name,ok in checks.items():
            require(ok,f"Negative {name} at {key}")
            rejected[name]+=1
    require(seen==set(lookup),"Missing sequences")
    result=dict(scope="Synthetic SSS sequences only, exact matching, no PBCH or radio",
                revision=revision,path=SOURCE,blob=blob,source_sha256=digest(source),
                functions=FUNCTIONS,license="AGPL-3.0-or-later",compiler=compiler,
                compiler_sha256=digest(Path(compiler).read_bytes()),arguments=flags,
                script_sha256=digest(Path(__file__).read_bytes()),harness_sha256=digest(harness),
                output_lf_sha256=digest(lines.encode("ascii")),pci=504,sf0=504,sf5=504,
                sequences=len(seen),chips=62*len(seen),mismatches=0,rejected=rejected)
    (HERE/"sss_results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    run()
