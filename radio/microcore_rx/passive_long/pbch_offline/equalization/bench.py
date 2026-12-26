"""Synthetic PBCH grid check. Run with python -B bench.py in an MSVC x64 shell."""
from collections import Counter
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
REF=HERE.parent/"reference"
sys.path.insert(0,str(REF))
from solve import inputs, compile_program, request, digest, require, FIELDS
from compare import interpret

PACK=struct.Struct("<ii584f")
OUT=struct.Struct("<240i480f")
LEVEL={"+":1,"-":-1,"0":0}
SYMBOL={v:k for k,v in LEVEL.items()}


def fragments(root):
    """Splice literal lines into temporary code only."""
    data=(Path(root)/"components/lte_phy/dl_rar.c").read_bytes()
    lines=data.splitlines(keepends=True)
    parts={f"{a}-{b}":b"".join(lines[a-1:b]) for a,b in [(253,257),(974,984),(2356,2387)]}
    template=(HERE/"harness.cpp.in").read_bytes()
    code=template.replace(b"// HELPERS",parts["253-257"]+parts["974-984"])
    code=code.replace(b"// EQUALIZER",parts["2356-2387"])
    return code,dict(dl=digest(data),template=digest(template),unit=digest(code),
                     lines={name:digest(v) for name,v in parts.items()})


def flat(values):
    return [f for x in values for f in (x.real,x.imag)]


def inverse(h,g,r,s):
    """Cramer's rule on the measured vector [r, conjugate(s)]."""
    a,b,c,d=h,-g,g.conjugate(),h.conjugate()
    y=s.conjugate()
    det=a*d-b*c
    return (r*d-b*y)/det, ((a*y-c*r)/det).conjugate()


def fixture(case):
    """Condition positions on decoder PCI and leave non-data bins poisoned."""
    pci=case["decoder"]
    ports=case["ports"] or 1
    roots=(1+0j,1j,-1+0j,-1j)
    hp=[roots[(case["index"]+p)%4] if p<ports else 0j for p in range(4)]
    levels=list(map(LEVEL.get,case["soft"]))
    grid=[complex(13,-17)]*288
    positions=[]
    control=[]
    for l,count in zip(range(7,11),(48,48,72,72)):
        # Remove the reserved residue in each group of three on symbols 7 and 8.
        ks=[k for k in range(264,336) if l>=9 or (k-264)%3!=pci%3]
        require(len(ks)==count,"RE count")
        for j in range(0,count,2):
            offset=len(control)
            x,y,u,v=levels[offset:offset+4]
            d0,d1=complex(x,y),complex(u,v)
            a,b=((j//2)%2,2+(j//2)%2) if ports==4 else (0,1)
            h,g=hp[a],hp[b]
            r=h*d0-g*d1.conjugate()
            s=h*d1+g*d0.conjugate()
            for k,value in zip(ks[j:j+2],(r,s)):
                grid[(l-7)*72+k-264]=value
                positions.append(1000*l+k)
            control.extend(flat(inverse(h,g,r,s)))
    return PACK.pack(pci,ports,*flat(hp+grid)),positions,control,levels


def first_diff(observed,expected):
    require(len(observed)==len(expected),"Size")
    return next((dict(offset=i,actual=a,expected=b) for i,(a,b)
                 in enumerate(zip(observed,expected)) if a!=b),None)


def main():
    cases,original,unit,meta=inputs()
    prov=json.loads((REF/"provenance.json").read_bytes())
    saved=json.loads((REF/"comparison.json").read_bytes())
    checks={**prov["sha256"],**saved["outputs"],"compare.py":saved["comparison_sha256"],
            "provenance.json":saved["provenance_sha256"]}
    for name,h in checks.items():
        require(digest((REF/name).read_bytes())==h,name)
    compiler=shutil.which("cl")
    require(compiler and digest(Path(compiler).read_bytes())==prov["compiler_sha256"]==meta["compiler_sha256"],"Compiler")
    code,hashes=fragments(meta["source"]["root"])
    hashes.update(bench=digest(Path(__file__).read_bytes()),vectors=meta["protocol"]["vectors_sha256"],
                  baseline=meta["result_sha256"],reference=checks,compiler=prov["compiler_sha256"])
    flags=["/std:c++17","/O2","/EHsc","/W4","grid.cpp","/Fe:grid.exe"]
    fixtures=[fixture(c) for c in cases]
    wire=b"".join(f[0] for f in fixtures)
    rows=[]
    passed=[]
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        builds=[compile_program(folder,compiler,code,flags)]
        output=subprocess.check_output([folder/"grid.exe"],input=wire,cwd=folder)
        require(len(output)==OUT.size*len(cases),"Output size")
        for case,(block,positions,control,levels) in zip(cases,fixtures):
            i=case["index"]
            start=i*OUT.size
            packet=output[start:start+OUT.size]
            values=OUT.unpack(packet)
            result=values[240:]
            errors=dict(positions=first_diff(values[:240],positions),matrix=first_diff(result,control),
                        frozen=first_diff(result,levels))
            row=dict(index=i,kind=case["kind"],pci=case["pci"],decoder=case["decoder"],
                     ports=case["ports"] or 1,grid_sha256=digest(block),positions_sha256=digest(packet[:960]),
                     post_sha256=digest(packet[960:]),pre_sha256=digest(struct.pack("<480f",*levels)),
                     matrix_sha256=digest(struct.pack("<480f",*control)),
                     failures={k:v for k,v in errors.items() if v is not None})
            rows.append(row)
            if not row["failures"]:
                # Bijective text transport on the exact alphabet, ignoring only signed zero.
                passed.append(dict(case,soft="".join(SYMBOL[f] for f in result)))
        data=request(passed)
        require(data==request([cases[c["index"]] for c in passed]),"Input changed")
        builds.append(compile_program(folder,compiler,unit,meta["flags"]))
        builds.append(compile_program(folder,compiler,(REF/"exact.cpp").read_bytes(),prov["flags"]))
        tail=subprocess.check_output([folder/"pbch.exe"],input=data,cwd=folder)
        exact=subprocess.check_output([folder/"exact.exe"],input=data,cwd=folder)
    old_scores=(REF/"scores.txt").read_bytes().splitlines(keepends=True)
    scores=exact.splitlines(keepends=True)
    baseline=[json.loads(s) for s in (REF/"decisions.jsonl").read_bytes().splitlines()]
    require(len(tail.splitlines())==len(passed) and len(scores)==4*len(passed),"Decoder lengths")
    hits=0
    for n,(case,line) in enumerate(zip(passed,tail.splitlines())):
        i=case["index"]
        row=rows[i]
        idx,*fields=map(int,line.split())
        require(idx==i and len(fields)==len(FIELDS),"Tail order")
        observed=dict(zip(FIELDS,fields))
        chosen=None
        decision=dict.fromkeys(FIELDS,0)
        for seg in range(4):
            score=scores[n*4+seg]
            index,s,metric,paths,word=map(int,score.split())
            require((index,s)==(i,seg),"Reference order")
            if score!=old_scores[4*i+seg]:
                row["failures"][f"segment{seg}"]=score.decode().strip()
            else:
                hits+=1
            trial=interpret(word,s)["fields"]
            if chosen is None and trial["raw"]:
                decision,chosen=trial,s
        if observed!=original[i]["observed"]:
            row["failures"]["tail"]=observed
        if decision!=baseline[i]["exact"] or chosen!=baseline[i]["first"] or decision!=observed:
            row["failures"]["decision"]=decision
        row.update(first=chosen,observed=observed,expected=case["expected"],exact=decision)
    hashes.update(input=digest(wire),output=digest(output),transport=digest(data),
                  scores=digest(exact),tail=digest(tail))
    details=b"".join((json.dumps(row,sort_keys=True)+"\n").encode() for row in rows)
    hashes["cases"]=digest(details)
    (HERE/"cases.jsonl").write_bytes(details)
    failures=[r for r in rows if r["failures"]]
    unexpected=[r for r in rows if "observed" in r and r["observed"]!=r["expected"]]
    stats=dict(cases=len(rows),exact_inputs=len(passed),samples=len(passed)*480,
               positions=len(passed)*240,by_kind=dict(Counter(c["kind"] for c in passed)),
               scores_identical=hits,unchanged=len(rows)-len(failures),failed=len(failures),
               first_failure=next(iter(failures),None),unexpected=unexpected,
               flags=[flags,meta["flags"],prov["flags"]],builds=builds,sha256=hashes)
    (HERE/"report.json").write_bytes((json.dumps(stats,indent=2)+"\n").encode())
    print(len(passed),hits,len(failures),[r["index"] for r in unexpected])
    require(not failures,"See cases.jsonl")


if __name__=="__main__":
    main()
