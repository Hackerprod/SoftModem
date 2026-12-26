"""Run the paired public-broadcast experiment. Persist aggregate counters only."""
import hashlib
import json
import re
import sys
import time
from pathlib import Path
import serial

PLAN = [(0,"BI"),(0,"BD"),(40,"BD"),(40,"BI"),(0,"BD"),(0,"BI"),(40,"BI"),(40,"BD")]

def decode(line, keys):
    """Reject unexpected fields and arbitrary serial output."""
    if not re.fullmatch(rb"MIB(?: [a-z0-9_]+=\d+)+", line):
        raise ValueError("Malformed counters")
    row = {k:int(v) for k,v in re.findall(r"([a-z0-9_]+)=(\d+)",line.decode())}
    if set(row)!=keys or len(row)!=line.count(b"="):
        raise ValueError("Unexpected counter schema")
    return row

def reset(s):
    s.dtr=False
    s.rts=True
    time.sleep(.2)
    s.reset_input_buffer()
    s.rts=False
    end=time.monotonic()+10
    while time.monotonic()<end:
        line=s.readline().strip()
        if line==b"READY":
            return
        if re.fullmatch(rb"ERR init=-?\d+",line):
            raise RuntimeError(line.decode())
    raise RuntimeError("Receiver not ready")

def main(port, image, output):
    target=Path(output)
    keys=set(Path("age_fields.txt").read_text().split())
    data={"sha256":hashlib.sha256(Path(image).read_bytes()).hexdigest(),"sessions":[]}
    with target.open("x") as f:
        json.dump(data,f)
    with serial.Serial(port,115200,timeout=1) as s:
        for offset,order in PLAN:
            session={"offset":offset,"order":order,"rows":[],"status":"started"}
            data["sessions"].append(session)
            target.write_text(json.dumps(data,indent=2))
            try:
                reset(s)
                started=time.monotonic()
                s.write(f"mib {2165000+offset} 6 {order}\n".encode())
                while len(session["rows"])<1:
                    line=s.readline().strip()
                    if time.monotonic()-started>100:
                        raise RuntimeError("No complete reply")
                    if line.startswith((b"ERR",b"Guru",b"assert",b"READY",b"ESP-ROM")):
                        raise RuntimeError("Device error or reset")
                    if line.startswith(b"MIB "):
                        row=decode(line,keys)
                        session["rows"].append(row)
                        print(len(data["sessions"]),order,offset,*[row[k] for k in
                          "arm pss matches hits40 attempts crc confirmed cfi_cap cfi_sync si_crc sib1 errors".split()],flush=True)
                session.update(status="complete",seconds=round(time.monotonic()-started,2))
            except (RuntimeError,ValueError) as e:
                session["status"]=str(e)
                print(session["status"],flush=True)
            target.write_text(json.dumps(data,indent=2))
            if session["status"]!="complete":
                break

if __name__=="__main__":
    main(*sys.argv[1:])

