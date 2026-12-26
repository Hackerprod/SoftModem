"""Known-start offline receiver comparison, MSVC x64 and NumPy."""
import json,sys,struct,subprocess,shutil,tempfile
from pathlib import Path
from itertools import chain
import numpy as np

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE/"reference"))
from solve import compile_program,digest,require,FIELDS
from compare import interpret
from run import source,MAIN,ENTRY
from vectors import TAPS

ROOT=Path("D:/SkynetScratch/mcrx01")
LAYOUT=np.dtype([(n,t,s) for n,t,s in [
    ("positions","<i4",240),("time","<c8",4096),("bins","<c8",4096),
    ("crs","<c8",100),("channel","<c8",200),("interpolated","<c8",240),("soft","<f4",480)]])

DRIVER=br"""
#include <io.h>
#include <fcntl.h>
int main(void) {
    _setmode(_fileno(stdin),_O_BINARY);
    unsigned PCI;
    float soft[480];
    while(fread(&PCI,4,1,stdin)) {
        if(!fread(soft,sizeof soft,1,stdin)) return 1;
        struct esp_sdr_mib m;
        int raw=decode(PCI,soft,&m);
        printf("%d %d %d %d %d %d %d %d\n",raw,m.ok,m.nprb,m.phich_ext,
               m.phich_res,m.sfn,m.ports,(int)usable(&m));
        trace_all(PCI,soft,&m);
    }
    return 0;
}
"""


def units():
    """Keep the C decision path intact. A second copy traces all four words."""
    unit,meta=source(ROOT)
    dl=(ROOT/"components/lte_phy/dl_rar.c").read_bytes().splitlines(True)
    rx=(ROOT/"components/esp_sdr/include/esp_sdr/esp_sdr_rx.h").read_bytes()
    meta["rx"]=digest(rx)
    def lines(a,b):
        return b"".join(dl[a-1:b])
    state=unit[:unit.index(b"struct esp_sdr_mib {")]
    gold=unit[unit.index(b"#define SEQUENCE_SEED_LEN"):unit.index(b"static const uint8_t CONV_PERM")]
    header=state+gold+lines(36,56)+lines(61,74)+b"".join(rx.splitlines(True)[87:97])
    helpers=lines(80,154)+lines(206,209)+lines(236,250)+lines(253,257)+lines(974,984)
    cpp=(HERE/"frontend.in").read_bytes().replace(b"// PREFIX",header).replace(
        b"// FUNCTIONS",helpers).replace(b"// BODY",lines(2349,2387))
    c=unit.removesuffix(MAIN.encode())
    trace=c[c.index(ENTRY.encode()):]
    trace=trace[:trace.index(b"unsigned crc = dl_crc16(bits, 24);")]
    trace=trace.replace(b"int decode(",b"int trace_all(")+br"""
        for(int j=0;j<40;j++) putchar('0'+bits[j]);
        putchar('\n');
    }
    return 0;
}
"""
    return cpp,c+trace+DRIVER,meta


def signs(seed,n):
    """Step the two shift registers independently of the encoder."""
    a,b=1,seed
    out=[]
    for t in range(1600+n):
        if t>=1600:
            out.append(1-2*((a^b)&1))
        a=(a>>1)|(((a^(a>>3))&1)<<30)
        b=(b>>1)|(((b^(b>>1)^(b>>2)^(b>>3))&1)<<30)
    return np.array(out)


def reference(block,c):
    """Direct time coordinates, double FFT, independent matrix inversion."""
    words=np.frombuffer(block,"<u4").astype(np.int64)
    unpack=lambda x: ((x+512)%1024)-512
    iq=unpack(words>>10)+1j*unpack(words)
    pci=c["pci"]
    t=7680+80+np.arange(4)[:,None]*1096+np.arange(1024)
    td=np.interp(t*25/24,np.arange(len(iq)),iq)*np.exp(-2j*np.pi*c["cfo"]*t/15360000)
    bins=np.fft.fft(td)
    used=bins[:,np.r_[-300:0,1:301]]
    seq=signs(1024*15*(2*pci+1)+2*pci+1,320)[120:]
    pilot=(seq[::2]+1j*seq[1::2])/np.sqrt(2)
    chan=[]
    estimates=[]
    for port in (0,1):
        coords=np.arange((pci+3*port)%6,600,6)
        chan.append(used[0,coords]/pilot)
        estimates.append(np.interp(np.arange(600),coords,chan[-1]))
    pos,means,out=[],[],[]
    for l,count in enumerate([48,48,72,72]):
        indices=np.arange(264,336)
        if l<2:
            indices=indices[(indices-pci)%3!=0]
        require(len(indices)==count,"Layout")
        pos.extend((l+7)*1000+indices)
        for pair in indices.reshape(-1,2):
            h,g=[x[pair].mean() for x in estimates]
            means.extend([h,g])
            r,s=used[l,pair]
            mat=np.array([[h,-g],[g.conjugate(),h.conjugate()]])
            if h==g==0:
                x=y=0j
            else:
                x,y=np.linalg.solve(mat,[r,s.conjugate()])
            out.extend([x.real,x.imag,y.real,-y.imag])
    return dict(positions=np.array(pos),time=td.flatten(),bins=bins.flatten(),crs=pilot,
                channel=np.ravel(chan),interpolated=np.array(means),soft=np.array(out))


def trellis(values,pci):
    """Use arbitrary precision integers on the exact binary scale of the inputs."""
    pairs=[float(x).as_integer_ratio() for x in values]
    scale=max(d for _,d in pairs)
    weights=[x*(scale//d) for x,d in pairs]
    signs4=signs(pci,1920).reshape(4,480).tolist()
    order=sorted(range(40),key=lambda i:(int(f"{((i+24)%32)^1:05b}"[::-1],2),i))
    masks=[sum(1<<t for t in taps) for taps in TAPS]
    factors=[[1-2*((s&m).bit_count()%2) for m in masks] for s in range(64)]
    for chips in signs4:
        serial=[sum(weights[k]*chips[k] for k in range(j,480,120)) for j in range(120)]
        llr=[[serial[order.index(t)+40*d] for d in range(3)] for t in range(40)]
        branch=[[a*x+b*y+c*z for x,y,z in factors] for a,b,c in llr]
        # Tuple order maximizes correlation then minimizes the unsigned word.
        penalty=-2*sum(map(abs,weights))-1
        winners=[]
        for first in range(64):
            work=[(penalty,0,0)]*64
            work[first]=(0,0,1)
            for step in branch:
                nxt=[]
                for s,w in enumerate(step):
                    a,x,n=work[s>>1]
                    b,y,m=work[(s>>1)+32]
                    a+=w
                    b-=w
                    word=x if a>b else y if b>a else min(x,y)
                    nxt.append((max(a,b),word*2+(s&1),n if a>b else m if b>a else n+m))
                work=nxt
            winners.append(work[first])
        best=max(a for a,_,_ in winners)
        word=min(v for a,v,_ in winners if a==best)
        count=sum(n for a,_,n in winners if a==best)
        def score(value):
            state=value&63
            total=0
            for t in range(40):
                reg=state*2+((value>>(39-t))&1)
                state=reg&63
                total+=branch[t][state]*(-1 if reg>=64 else 1)
            return total
        require(score(word)==best and 1<=count<=2**40,"Circular path")
        yield word,count,best,scale,score


def execute(data,cases):
    """Compile and run exclusively in a temporary directory."""
    compiler=shutil.which("cl")
    cpp,c,meta=units()
    flags=[["/std:c++17","/O2","/EHsc","/W4","front.cpp","/Fe:front.exe"],
           ["/std:c11","/Od","/W4","tail.c","/Fe:tail.exe"]]
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        builds=[compile_program(folder,compiler,src,opts) for src,opts in zip([cpp,c],flags)]
        wire=b"".join(struct.pack("<ii",r["pci"],r["cfo"])+block for block,r in zip(data,cases))
        raw=subprocess.check_output([folder/"front.exe"],cwd=folder,input=wire)
        outputs=np.frombuffer(raw,LAYOUT)
        require(len(outputs)==12 and np.isfinite(outputs["soft"]).all(),"Invalid soft input")
        wire=b"".join(struct.pack("<i",r["pci"])+out["soft"].tobytes() for r,out in zip(cases,outputs))
        trace=subprocess.check_output([folder/"tail.exe"],cwd=folder,input=wire)
        require(len(trace.splitlines())==60,"Trace length")
    return outputs,trace.splitlines(),dict(source=meta,compiler=digest(Path(compiler).read_bytes()),
        flags=flags,builds=builds,cpp=digest(cpp),tail=digest(c),output=digest(raw),trace=digest(trace))


def measure(block,c,out,trace,tols):
    """Separate numeric errors, path differences and externally visible decisions."""
    ref=reference(block,c)
    checks={}
    for name,v in ref.items():
        absolute,relative=tols.get(name,[0,0])
        err=np.abs(out[name]-v)
        bad=np.flatnonzero(~np.isfinite(err)|(err>absolute+relative*np.abs(v)))
        checks[name]=dict(max_abs=float(err.max()),failed=len(bad),size=len(v),
            first=int(bad[0]) if len(bad) else None,c_hash=digest(out[name].tobytes()),
            ref_hash=digest(v.tobytes()))
    fields=dict(zip(FIELDS,map(int,trace[0].split())))
    paths=[]
    for seg,(x,y) in enumerate(zip(trellis(out["soft"],c["pci"]),trellis(ref["soft"],c["pci"]))):
        word=int(trace[seg+1],2)
        row=dict(segment=seg,c=interpret(word,seg))
        for name,(winner,count,best,scale,score) in zip(("same","numpy"),(x,y)):
            gap=best-score(word)
            require(gap>=0,"Negative gap")
            row[name]=dict(**interpret(winner,seg),optima=count,score=best/scale,
                           c_gap=gap/scale,classification="same" if winner==word else
                           "tied" if not gap else "suboptimal")
        paths.append(row)
    decisions={}
    for name in ("c","same","numpy"):
        first=next((i for i,p in enumerate(paths) if p[name]["fields"]["raw"]),None)
        decisions[name]=dict(first=first,fields=paths[first][name]["fields"] if first is not None
                             else dict.fromkeys(FIELDS,0))
    require(decisions["c"]["fields"]==fields,"Trace does not reproduce C")
    mismatch=[name for name,r in decisions.items() if r["fields"]!=c["expected"]]
    failures=[name for name,r in checks.items() if r["failed"]]
    if len({d["first"] for d in decisions.values()})!=1:
        failures.append("first")
    if mismatch:
        failures.append("fields")
    unexpected=[(name,p["segment"]) for name in decisions for p in paths
                if p[name]["fields"]["raw"] and p[name]["fields"]!=c["expected"]]
    if unexpected:
        failures.append("unexpected_raw")
    return dict(checks=checks,paths=paths,decisions=decisions,failures=failures,
                mismatched=mismatch,unexpected=unexpected)


def main():
    protocol=(HERE/"protocol.json").read_bytes()
    p=json.loads(protocol)
    raw=(HERE/"iq.bin").read_bytes()
    require(digest(raw)==p["sha256"]=="f279e6e8f6691ad8fcbd752e12f9e20cf9e2c3cbf39e19cdf82517c54787ac61","Frozen IQ")
    require(digest((HERE/"freeze.py").read_bytes())==p["generator"] and
            digest((BASE/"vectors.py").read_bytes())==p["encoder"],"Generators")
    n=4*p["samples"]
    blocks=[raw[i:i+n] for i in range(0,len(raw),n)]
    cases=p["cases"]
    require(len(blocks)==len(cases)==12 and all(digest(b)==c["sha256"] for b,c in zip(blocks,cases)),"Cases")
    outputs,trace,meta=execute(blocks,cases)
    rows=[]
    for i,(block,c,out) in enumerate(zip(blocks,cases,outputs)):
        row=measure(block,c,out,trace[i*5:i*5+5],p["tolerances"])
        rows.append(row)
        print(i,c["kind"],row["failures"],row["decisions"]["c"]["first"],flush=True)
    details=json.dumps(rows,indent=2,allow_nan=False).encode()
    (HERE/"results.json").write_bytes(details)
    summary=dict(meta=meta,numpy=np.__version__,python=sys.version,protocol=digest(protocol),
                 files={str(path.name):digest(path.read_bytes()) for path in
                        (Path(__file__),HERE/"frontend.in",BASE/"reference/compare.py",BASE/"run.py",BASE/"reference/solve.py")},
                 results=digest(details),passed=sum(not r["failures"] for r in rows),
                 maximum={k:max(r["checks"][k]["max_abs"] for r in rows) for k in rows[0]["checks"]},
                 classifications={k:{label:sum(t[k]["classification"]==label for r in rows for t in r["paths"])
                    for label in ["same","tied","suboptimal"]} for k in ["same","numpy"]})
    (HERE/"report.json").write_text(json.dumps(summary,indent=2),encoding="utf8")
    print(summary["maximum"],summary["classifications"])
    require(summary["passed"]==12,"See results.json")


if __name__=="__main__":
    main()
