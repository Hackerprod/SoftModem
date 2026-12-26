"""Run four paired passive broadcast sessions; persist aggregate counters only."""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import serial

import collect_center as center
from collect_frontstats import EXTRA, TRACE as FRONT_TRACE

# Store only the predeclared receiver counters.
SI_KEYS=set("p_locked p_aligned p_nominal p_strong p_identified p_same p_sf5 p_residual p_compatible p_synced p_cfi1 p_cfi2 p_cfi3 p_controls support50 support4 regs si_pairs si_cap timing_ok sync_error sf5 coh_ok cp_ok nominal_ok cfo_ok synced controls cfi1 cfi2 cfi3 invalid observed wrong upstream1 upstream2 upstream3 si_attempts si_retry si_errors grants si_crc sib1 sib1_with_cfi".split())

# Four independent resets at the fixed control setting; never retry a session.
PLAN = [(0, "AB")] * 4
TRACE = FRONT_TRACE | EXTRA
MIB = center.TOTAL
PAIR = {"first", "equal", "different"} | {
    f"{tag}{r}{stage}{i}" for tag, n in (("p",6), ("c",4))
    for r in range(2) for stage in range(4) for i in range(n)
}


class DeviceStopError(RuntimeError):
    """Signal a receiver reset or device error that ends the batch."""


def decode_counters(line, tag, keys):
    """Validate one tagged line and accept only its declared integer counters."""
    pattern = rb"(?:" + tag.encode("ascii") + rb")(?: [a-z0-9_]+=-?\d+)+"
    if not re.fullmatch(pattern, line):
        raise ValueError("Malformed " + tag + " counters")
    row = {
        key: int(value)
        for key, value in re.findall(r"([a-z0-9_]+)=(-?\d+)", line.decode("ascii"))
    }
    if set(row) != keys or len(row) != line.count(b"="):
        raise ValueError("Unexpected " + tag + " counter schema")
    return row


def collect_session(serial_port, session):
    """Reset once, then retain validated TRACE, SI, and MIB counters or failure."""
    try:
        center.reset(serial_port)
    except RuntimeError as error:
        raise DeviceStopError(str(error)) from error
    session["check"] = True
    session["trace"] = []
    started = time.monotonic()
    serial_port.write(f"mib {2165000 + session['tune_offset']} 6 {session['order']}\n".encode())
    while not session.get("si") or not session.get("mib"):
        if time.monotonic() - started > 320:
            raise RuntimeError("Timed out waiting for SI and MIB counters")
        line = serial_port.readline().strip()
        if line.startswith((b"ERR", b"Guru", b"assert", b"READY", b"ESP-ROM")):
            raise DeviceStopError("Device error or reset")
        if line.startswith(b"TRACE "):
            session["trace"].append(decode_counters(line, "TRACE", TRACE))
        elif line.startswith(b"CMP "):
            keys = {"second","later","repeated"} | {f"d{a}{j}" for a in range(2) for j in range(4)}
            session["cmp"] = decode_counters(line, "CMP", keys)
        elif line.startswith(b"GRID "):
            keys = {f"{k}{a}" for k in ("bad","error","votes") for a in range(2)}
            keys |= {f"{k}{a}{j}" for k,n in (("r",3),("c",4)) for a in range(2) for j in range(n)}
            keys |= {f"w{a}{k}{j}" for a in range(2) for k in range(3) for j in range(9)}
            keys |= {f"p{a}{o}{k}{i}" for a in range(2) for o in range(2)
                     for k in range(3) for i in range(4)}
            session["grid"] = decode_counters(line, "GRID", keys)
        elif line.startswith(b"ALT "):
            keys = {"missing","equal","diff","errors"} | {
                f"{tag}{a}{b}" for tag,m,n in (("a",3,4),("r",2,3))
                for a in range(m) for b in range(n)}
            session["alt"] = decode_counters(line, "ALT", keys)
        elif line.startswith(b"WIN "):
            keys = {"bad"} | {f"w{i}{j}" for i in range(3) for j in range(9)}
            session["win"] = decode_counters(line, "WIN", keys)
        elif line.startswith(b"PAIR "):
            session["pair"] = decode_counters(line, "PAIR", PAIR)
        elif line.startswith(b"SI "):
            session["si"] = decode_counters(line, "SI", SI_KEYS)
        elif line.startswith(b"MIB "):
            session["mib"] = decode_counters(line, "MIB", MIB)
    session.update(status="complete", seconds=round(time.monotonic() - started, 2))


def main(port, image, output):
    """Keep the predeclared series size and save every outcome."""
    target = Path(output)
    data = {"sha256": hashlib.sha256(Path(image).read_bytes()).hexdigest(), "sessions": []}
    with target.open("x", encoding="utf-8") as handle:
        json.dump(data, handle)
    with serial.Serial(port, 115200, timeout=1) as serial_port:
        plan = [(0, "AB")] * 9 if Path(image).stem in ("broadcast_contrast","broadcast_grid","broadcast_reverse") else PLAN
        for index, (offset, order) in enumerate(plan, start=1):
            session = {
                "index": index,
                "order": order,
                "tune_offset": offset,
                "status": "started",
            }
            data["sessions"].append(session)
            target.write_text(json.dumps(data, indent=2), encoding="utf-8")
            stop_batch = False
            try:
                collect_session(serial_port, session)
                print(index, "complete", flush=True)
            except (RuntimeError, ValueError) as error:
                session["status"] = str(error)
                print(index, session["status"], flush=True)
                stop_batch = isinstance(error, DeviceStopError)
            target.write_text(json.dumps(data, indent=2), encoding="utf-8")
            if stop_batch:
                break


if __name__ == "__main__":
    main(*sys.argv[1:])
