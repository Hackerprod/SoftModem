"""Read-only replay of the frozen cases with fresh compiler and process state."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from run import HERE, FIELDS, digest, frozen, require, source


def verify():
    summary=json.loads((HERE/"summary.json").read_text())
    cases,protocol=frozen()
    require(protocol==summary["protocol"],"Protocol changed")
    require(digest((HERE/"run.py").read_bytes())==summary["runner_sha256"],"Runner changed")
    data=(HERE/"results.jsonl").read_bytes()
    require(digest(data)==summary["result_sha256"],"Results changed")
    results=[json.loads(line) for line in data.splitlines()]
    require(len(results)==len(cases),"Count mismatch")
    unit,metadata=source(Path(summary["source"]["root"]))
    require(metadata==summary["source"],"Source mismatch")
    compiler=shutil.which("cl")
    require(compiler and digest(Path(compiler).read_bytes())==summary["compiler_sha256"],"Compiler mismatch")
    with tempfile.TemporaryDirectory() as folder:
        exe=Path(folder)/"pbch.exe"
        (Path(folder)/"pbch.c").write_bytes(unit)
        subprocess.run([compiler,*summary["flags"]],cwd=folder,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        def compare(group):
            stdin="".join(f"{c['index']} {c['decoder']} {c['soft']}\n" for c in group)
            output=subprocess.check_output([str(exe)],input=stdin.encode("ascii"),cwd=folder)
            lines=output.splitlines()
            require(len(lines)==len(group),"Truncated replay")
            for case,line in zip(group,lines):
                index,*values=map(int,line.split())
                r=results[index]
                require(index==case["index"]==r["index"] and len(values)==len(FIELDS),"Ordering")
                require(dict(zip(FIELDS,values))==r["observed"],"Replay changed")
                require(case["expected"]==r["expected"],"Expected fields changed")
        compare(cases)
        for r in summary["disagreements"]:
            compare([cases[r["index"]]])
    print(f"Reproduced {len(cases)} cases and {len(summary['disagreements'])} isolated discrepancies")


if __name__=="__main__":
    verify()
