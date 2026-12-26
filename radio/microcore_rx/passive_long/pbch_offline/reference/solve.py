"""Run the CRC-blind optimizer on every frozen vector before interpreting any MIB."""
from pathlib import Path
from datetime import datetime,timezone
import json
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent
BASE=HERE.parent
sys.path.insert(0,str(BASE))
from run import frozen,source,require,digest,FIELDS


def inputs():
    cases,protocol=frozen()
    meta=json.loads((BASE/"summary.json").read_text())
    require(protocol==meta["protocol"] and len(cases)==1936,"Frozen protocol")
    require(digest((BASE/"run.py").read_bytes())==meta["runner_sha256"],"Original wrapper")
    data=(BASE/"results.jsonl").read_bytes()
    require(digest(data)==meta["result_sha256"],"Original outcomes")
    original=[json.loads(s) for s in data.splitlines()]
    require(len(original)==len(cases),"Original length")
    unit,provenance=source(Path(meta["source"]["root"]))
    require(provenance==meta["source"],"Source fragments")
    return cases,original,unit,meta


def request(cases):
    return "".join(f"{c['index']} {c['decoder']} {c['soft']}\n" for c in cases).encode("ascii")


def compile_program(folder,compiler,src,flags):
    target=folder/flags[-2]
    target.write_bytes(src)
    proc=subprocess.run([compiler,*flags],cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    log=proc.stdout.decode("utf-8",errors="replace")
    require(proc.returncode==0,log)
    return log


def run():
    cases,original,unit,meta=inputs()
    compiler=shutil.which("cl")
    require(compiler and digest(Path(compiler).read_bytes())==meta["compiler_sha256"],"MSVC version")
    flags=["/std:c++17","/O2","/EHsc","/W4","exact.cpp","/Fe:exact.exe"]
    marker=b"(void)tb_viterbi(llr, 40, bits, tb, false, NULL);"
    require(unit.count(marker)==1,"Trace insertion point")
    traced=unit.replace(marker,marker+br"""
        fprintf(stderr, "%d ",seg);
        for(int trace_bit=0;trace_bit<40;trace_bit++) fputc('0'+bits[trace_bit],stderr);
        fputc('\n',stderr);
""")
    cpp=(HERE/"exact.cpp").read_bytes()
    provenance=dict(started=datetime.now(timezone.utc).isoformat(),compiler=compiler,
                    compiler_sha256=meta["compiler_sha256"],flags=flags,
                    original_flags=meta["flags"],original_harness=meta["source"]["harness_sha256"],
                    traced_harness=digest(traced),original_results=meta["result_sha256"],
                    vectors=meta["protocol"]["vectors_sha256"],fragments=meta["source"]["fragments"],
                    source_license=meta["source"]["license"],source_inputs=meta["source"]["inputs"],
                    sha256={n:digest((HERE/n).read_bytes()) for n in ("protocol.md","exact.cpp","solve.py")})
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        provenance["build"]=compile_program(folder,compiler,cpp,flags)
        output=subprocess.check_output([folder/"exact.exe"],input=request(cases),cwd=folder)
        require(len(output.splitlines())==7744,"Segment count")
        provenance["build_trace"]=compile_program(folder,compiler,traced,meta["flags"])
        trace=subprocess.run([folder/"pbch.exe"],input=request([cases[1093]]),cwd=folder,
                             stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
    reported=list(map(int,trace.stdout.split()))
    require(reported==[1093]+[original[1093]["observed"][k] for k in FIELDS],"Changed original result")
    for name,data in (("scores.txt",output),("trace1093.txt",trace.stderr)):
        provenance["sha256"][name]=digest(data)
        (HERE/name).write_bytes(data)
    provenance["trace_output"]=reported
    (HERE/"provenance.json").write_text(json.dumps(provenance,indent=2)+"\n",encoding="utf-8")
    print("Scored 7744 segments. Original case 1093 output unchanged.")


if __name__=="__main__":
    run()
