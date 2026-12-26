"""Collect public broadcast counters only. Never persist arbitrary UART output."""
import hashlib, json, re, sys, time
from pathlib import Path
import serial

port, image, name = sys.argv[1:4]
alternate = sys.argv[4:] == ["alternate"]
rounds = 16 if alternate else 7
tune = 2165040 if alternate else 2165000
out = Path(name)
data = dict(image=hashlib.sha256(Path(image).read_bytes()).hexdigest(), attempts=6, rounds=rounds, alternate=alternate, results=[])
with out.open("x") as f:
    json.dump(data, f)
with serial.Serial(port, 115200, timeout=1) as s:
    s.dtr = False
    s.rts = True
    time.sleep(.2)
    s.reset_input_buffer()
    s.rts = False
    ready = time.monotonic()
    while True:
        boot = s.readline().strip()
        if boot == b"READY":
            break
        if re.fullmatch(rb"ERR init=-?\d+",boot):
            data["init_error"] = int(boot.split(b"=")[1])
            out.write_text(json.dumps(data,indent=2))
            raise RuntimeError(boot)
        if time.monotonic()-ready > 10:
            raise RuntimeError("Receiver not ready")
    for i in range(data["attempts"]):
        row = {"trial": i+1, "status": "timeout"}
        t = time.monotonic()
        s.write(f"mib {tune} {rounds}\n".encode())
        while time.monotonic()-t < 60:
            line = s.readline().strip()
            if re.fullmatch(rb"MIB( [a-z0-9_]+=\d+)+", line):
                row.update({k:int(v) for k,v in re.findall(r"([a-z0-9_]+)=(\d+)",line.decode())})
                row["status"]="ok"
                break
            if line.startswith((b"ERR", b"Guru", b"panic",b"assert", b"ESP-ROM",b"READY")):
                row["status"]="reset_or_error"
                break
        row["seconds"]=round(time.monotonic()-t,2)
        data["results"].append(row)
        out.write_text(json.dumps(data,indent=2))
        print(i+1, row["status"],*[row.get(k) for k in "confirmed cfi_cap cfi_sync observed up1 up2 up3 grants si_crc sib1 errors".split()],flush=True)
        if row["status"]!="ok":
            break
