"""Solo recepcion: usa la orden `mib` del firmware ya instalado. No graba la placa.
Uso: escucha.py barrido salida.jsonl kHz_ini kHz_fin paso rondas | escucha.py lista salida.jsonl rondas kHz..."""
import json
import re
import sys
import time

import serial

mode, path = sys.argv[1:3]
if mode == "barrido":
    first, last, step, rounds = map(int, sys.argv[3:7])
    points = list(range(first, last + 1, step))
else:
    rounds = int(sys.argv[3])
    points = [int(x) for x in sys.argv[4:]]

port = serial.Serial()
port.port, port.baudrate, port.timeout = "COM4", 115200, 0.2
port.dtr = port.rts = False
port.open()


def line(limit):
    end, data = time.time() + limit, b""
    while time.time() < end:
        data += port.read(4096)
        *done, data = data[-20000:].split(bytes([10]))
        for raw in done:
            text = raw.decode("ascii", "replace").strip()
            if text.startswith(("MIB ", "ERR ", "READY")):
                return text
    return ""


port.rts = True
time.sleep(0.2)
port.rts = False
print("inicio:", line(8) or "sin READY", flush=True)
port.reset_input_buffer()
silent = 0
with open(path, "a", encoding="ascii") as out:
    for khz in points:
        port.write(b"mib %d %d\n" % (khz, rounds))
        text = line(60)
        silent = 0 if text else silent + 1
        if silent == 3:
            sys.exit("la placa no responde")
        out.write(json.dumps({"khz": khz, "rounds": rounds, "utc": time.strftime("%FT%TZ", time.gmtime()), "out": text}) + "\n")
        out.flush()
        found = dict(re.findall(r"(\w+)=(\S*)", text))
        if int(found.get("matches", 0)) or not text.startswith("MIB"):
            print(khz, {k: found.get(k) for k in ("matches", "pss_max", "sss_max", "real_cell", "crc", "phasebase")} if found else text, flush=True)
print("fin", flush=True)
