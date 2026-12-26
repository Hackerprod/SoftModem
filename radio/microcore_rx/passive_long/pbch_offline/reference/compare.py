"""Rescore the selected words and apply CRC and policy after exact decoding."""
import binascii
from collections import Counter
import json
from pathlib import Path
import sys

from solve import BASE,HERE,FIELDS,digest,inputs,require
from vectors import gold,TAPS


def rescore(case,seg,value):
    """Circular recoding checks each of the 480 sign products separately."""
    bits=list(map(int,f"{value:040b}"))
    coded=[]
    for ages in TAPS:
        v=[sum(bits[(t-lag)%40] for lag in ages)%2 for t in range(40)]
        for col in range(32):
            first=int(f"{col:05b}"[::-1],2)^1
            for k in (first,first+32):
                if k>=24:
                    coded.append(v[k-24])
    mask=gold(case["decoder"])
    total=0
    for i,s in enumerate(case["soft"]):
        sample=1 if s=="+" else -1 if s=="-" else 0
        total+=-sample if coded[i%120]^mask[480*seg+i] else sample
    return total


def interpret(value,seg):
    """Check just one preselected path, regardless of the number of tied paths."""
    payload=value>>16
    checksum=binascii.crc_hqx(payload.to_bytes(3,"big"),0)
    rx=value&65535
    mask=checksum^rx
    ports={0:1,65535:2,21845:4}.get(mask)
    result=dict.fromkeys(FIELDS,0)
    if payload and ports is not None:
        width=(6,15,25,50,75,100,-1,-1)[payload>>21]
        result.update(raw=1,ok=1,nprb=width,ports=ports,phich_ext=(payload>>20)&1,
                      phich_res=(payload>>18)&3,sfn=((payload>>10)&255)*4+seg,
                      usable=int(width>0))
    return dict(word=f"{value:010x}",payload=f"{payload:06x}",crc=f"{checksum:04x}",
                received=f"{rx:04x}",mask=f"{mask:04x}",fields=result)


def save_rows(name,rows):
    data="".join(json.dumps(r,sort_keys=True)+"\n" for r in rows).encode("ascii")
    (HERE/name).write_bytes(data)
    return digest(data)


def compare():
    cases,original,_,meta=inputs()
    provenance=json.loads((HERE/"provenance.json").read_text())
    require(provenance["vectors"]==meta["protocol"]["vectors_sha256"] and
            provenance["original_results"]==meta["result_sha256"],"Provenance")
    for name,h in provenance["sha256"].items():
        require(digest((HERE/name).read_bytes())==h,name)
    trace={}
    for line in (HERE/"trace1093.txt").read_text().splitlines():
        s,bits=line.split()
        require(len(bits)==40 and int(s)==len(trace),"Trace order")
        trace[int(s)]=int(bits,2)
    require(len(trace)==original[1093]["decoded_segment"]+1,"Early return")
    scores=(HERE/"scores.txt").read_text().splitlines()
    require(len(scores)==7744,"Segment count")
    decisions=[]
    segments=[]
    stats={}
    reached=None
    for i,case in enumerate(cases):
        old=original[i]
        require(old["index"]==i and old["expected"]==case["expected"],"Original order")
        first=None
        output=dict.fromkeys(FIELDS,0)
        for seg in range(4):
            idx,s,score,count,value=map(int,scores[4*i+seg].split())
            require((i,seg)==(idx,s) and 0<count<=2**40 and 0<=value<2**40,"Invalid DP result")
            require(rescore(case,seg,value)==score,"Score verification")
            if case["kind"]=="silence":
                require(score==value==0 and count==2**40,"Silence")
            elif case["kind"]!="wrong_pci" and case["segment"]==seg:
                require(score==480 and count==1 and value>>16==int(case["payload"],16),"Injected word")
            row=dict(index=i,kind=case["kind"],segment=seg,score=score,optimal_paths=count,
                     **interpret(value,seg))
            if first is None and row["fields"]["raw"]:
                first=seg
                output=row["fields"]
            if i==1093:
                row["original_trace"]=None
                if seg in trace:
                    word=trace[seg]
                    actual=rescore(case,seg,word)
                    require(actual<=score and (actual<score or count>1 or word==value),"Optimality")
                    label="suboptimal" if actual<score else "tied_optimum" if count>1 else "unique_optimum"
                    traced=interpret(word,seg)
                    if traced["fields"]["raw"] and reached is None:
                        reached=seg
                    row["original_trace"]=dict(score=actual,classification=label,gap=score-actual,**traced)
            segments.append(row)
        differences=[k for k in FIELDS if output[k]!=old["observed"][k]]
        expected_diff=[k for k in FIELDS if output[k]!=case["expected"][k]]
        decisions.append(dict(index=i,kind=case["kind"],decoder=case["decoder"],pci=case["pci"],
                              injected_segment=case["segment"],first=first,original_first=old["decoded_segment"],
                              exact=output,original=old["observed"],expected=case["expected"],
                              differs_from_original=differences,differs_from_expected=expected_diff))
        stats.setdefault(case["kind"],Counter()).update(n=1,raw=output["raw"],usable=output["usable"],
                    differences_from_original=int(bool(differences)),differences_from_expected=int(bool(expected_diff)))
    require(reached==original[1093]["decoded_segment"] and
            segments[1093*4+reached]["original_trace"]["fields"]==original[1093]["observed"],"Trace acceptance")
    outputs={"segments.jsonl":save_rows("segments.jsonl",segments),"decisions.jsonl":save_rows("decisions.jsonl",decisions)}
    frequencies=Counter(r["mask"] for r in segments if r["kind"]=="wrong_pci")
    syndromes=dict(segments=sum(frequencies.values()),distinct=len(frequencies),
                   equal_pairs=sum(n*(n-1)//2 for n in frequencies.values()),
                   maximum_multiplicity=max(frequencies.values()))
    summary=dict(wrong_pci_syndromes=syndromes,segments=len(segments),cases=len(cases),rescores=len(segments),
                 tied=sum(r["optimal_paths"]>1 for r in segments),stats=stats,
                 outputs=outputs,comparison_sha256=digest(Path(__file__).read_bytes()),
                 provenance_sha256=digest((HERE/"provenance.json").read_bytes()),
                 differences_from_original=[x for x in decisions if x["differs_from_original"]],
                 differences_from_expected=[x for x in decisions if x["differs_from_expected"]],
                 controls=decisions[1092:1095],case1093=segments[1093*4:1094*4])
    (HERE/"comparison.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    print(stats)
    print("ties",summary["tied"])
    for item in summary["case1093"]:
        print(item["segment"],item["word"],item["score"],item["optimal_paths"],item["original_trace"])
    print("differences from original",[x["index"] for x in summary["differences_from_original"]])
    print("differences from expected",[x["index"] for x in summary["differences_from_expected"]])


if __name__=="__main__":
    compare()
