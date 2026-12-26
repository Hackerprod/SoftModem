"""Run the paired public-broadcast experiment. Persist aggregate counters only."""
import hashlib
import json
import re
import sys
import time
from pathlib import Path
import serial

PLAN = [(0,'AB'),(40,'BA')]
TRACE=set("arm k cap frame deadline elapsed correction guard peak_start stage refs pred try crc valid confirmed error".split())
TOTAL=set("hypothesis weak scheduled bursts pss sss matches probes40 hits40 direct candidates anchor consensus age_ms probe2_ms pbch_ms alloc_error pbch_slots pbch_captures attempts crc valid confirmed decode_errors errors stack_min heap_init largest_init".split())

def decode(line, keys):
    """Reject unexpected fields and arbitrary serial output."""
    if not re.fullmatch(rb"(?:TRACE|MIB)(?: [a-z0-9_]+=-?\d+)+", line):
        raise ValueError("Malformed counters")
    row = {k:int(v) for k,v in re.findall(r"([a-z0-9_]+)=(-?\d+)",line.decode())}
    if set(row)!=keys or len(row)!=line.count(b"="):
        raise ValueError("Unexpected counter schema")
    return row

def reset(s):
    s.dtr=False
    s.rts=True
    time.sleep(.2)
    s.reset_input_buffer()
    s.rts=False
    checked=False
    end=time.monotonic()+10
    while time.monotonic()<end:
        line=s.readline().strip()
        if line==b"CHECK ok=1":
            checked=True
        if line==b"READY":
            if not checked: raise RuntimeError("Missing on-chip check")
            return
        if re.fullmatch(rb"ERR init=-?\d+",line):
            raise RuntimeError(line.decode())
    raise RuntimeError("Receiver not ready")

def main(port, image, output, trace_schema=TRACE):
    target=Path(output)
    keys=TOTAL
    data={"sha256":hashlib.sha256(Path(image).read_bytes()).hexdigest(),"sessions":[]}
    with target.open("x") as f:
        json.dump(data,f)
    with serial.Serial(port,115200,timeout=1) as s:
        for offset,order in PLAN:
            session={"order":order,"tune_offset":offset,"trace":[],"rows":[],"status":"started"}
            data["sessions"].append(session)
            target.write_text(json.dumps(data,indent=2))
            try:
                reset(s)
                session["check"]=True
                started=time.monotonic()
                s.write(f"mib {2165000+offset} 6 {order}\n".encode())
                while len(session["rows"])<1:
                    line=s.readline().strip()
                    if time.monotonic()-started>320:
                        raise RuntimeError("No complete reply")
                    if line.startswith((b"ERR",b"Guru",b"assert",b"READY",b"ESP-ROM")):
                        raise RuntimeError("Device error or reset")
                    if line.startswith(b"TRACE "):
                        session["trace"].append(decode(line,trace_schema))
                        if len(session["trace"]) % 24 == 0:
                            # Keep aggregate counters available during the long run.
                            tmp=target.with_suffix(".part")
                            tmp.write_text(json.dumps(data))
                            try: tmp.replace(target)
                            except PermissionError: pass
                    if line.startswith(b"MIB "):
                        row=decode(line,keys)
                        session["rows"].append(row)
                        print(len(data["sessions"]),order,offset,*[row[k] for k in
                          "pss matches hits40 pbch_captures attempts crc valid confirmed decode_errors errors".split()],flush=True)
                session.update(status="complete",seconds=round(time.monotonic()-started,2))
            except (RuntimeError,ValueError) as e:
                session["status"]=str(e)
                print(session["status"],flush=True)
            target.write_text(json.dumps(data,indent=2))
            if session["status"]!="complete":
                break

if __name__=="__main__":
    main(*sys.argv[1:])
