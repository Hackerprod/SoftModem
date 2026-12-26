"""Single use RX campaign. Run python -B capture.py CORE PORT."""
import contextlib
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
ARTIFACTS=("bin/recovery_joint.bin","bin/long.bin","bin/lte_long.elf","lte_long.c",
           "analyze_adapt.py","adapt_clock.h","adaptive.inc","adapt_gate.h","session.inc",
           "run_long.py","passive_long/capture.py","passive_long/protocol.md")
def utc():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path,obj):
    """An evidence file can be created only once."""
    with path.open("x",encoding="utf-8") as fp:
        json.dump(obj,fp,indent=2)
        fp.write("\n")


def plan():
    """No adaptive schedule or replacement trials."""
    slots=[]
    for i,k in enumerate("ABBA",1):
        khz={"A":2165000,"B":2165040}[k]
        slots.append(dict(order=i,channel=k,khz=khz,log=f"logs/{i:02d}-{k}.txt",
                          commands=[f"run lte_long {khz} 6 -9100 {j}" for j in range(1,4)]))
    return slots


def capture(core,port):
    """Freeze the protocol before opening the first link."""
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(ROOT))
    from run_long import Log
    core=Path(core).resolve(strict=True)
    if core.is_file():
        core=core.parent
    sys.path.insert(0,str(core))
    from microcore import Link
    protocol=dict(created=utc(),port=port,plan=plan(),microcore_sha256=sha(core/"microcore.py"),
                  sha256={name:sha(ROOT/name) for name in ARTIFACTS})
    if any((HERE/n).exists() for n in ("logs","protocol.json","manifest.json")):
        raise FileExistsError("Campaign already reserved. Existing files preserved.")
    (HERE/"logs").mkdir()
    save(HERE/"protocol.json",protocol)
    results=[]
    for slot in protocol["plan"]:
        path=HERE/slot["log"]
        print(slot["order"],slot["commands"],flush=True)
        row=dict(slot,start=utc(),state="technical",segments=[])
        with path.open("x",encoding="utf-8",buffering=1) as fp:
            try:
                output=Log(fp)
                with Link(port) as board, contextlib.redirect_stdout(output):
                    board.ser.timeout=6
                    # No reconnect, pause or additional acquisition between segments.
                    for part in (1,2,3):
                        print("SEGMENT",part,flush=True)
                        entry=dict(part=part,start=utc())
                        row["segments"].append(entry)
                        result=board.request("run","lte_long",slot["khz"],6,-9100,part,retry=False)
                        print(result,flush=True)
                        entry.update(result=result,end=utc())
                        if result!="CODIGO 0" or not output.acquired:
                            break
                if result=="CODIGO 0":
                    row["state"]="returned"
            except Exception as exc:
                row["error"]=f"{type(exc).__name__}: {exc}"
        row.update(end=utc(),sha256=sha(path))
        save(path.with_suffix(".json"),row)
        results.append(row)
        print(row["state"],row["end"],flush=True)
    save(HERE/"manifest.json",dict(protocol_sha256=sha(HERE/"protocol.json"),attempts=results))


if __name__=="__main__":
    capture(*sys.argv[1:])
