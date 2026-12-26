"""Puente binario para el banco local QEMU y la placa de laboratorio por UART."""

import argparse
import json
import re
import subprocess
import time
from pathlib import Path

BAUD = 115200
CASES = ("ok", "ok", "ok", "silent", "wrong")
PLANNED = len(CASES)
COMMAND = re.compile(rb"RESET|ATTACH|DETACH|DATA|TIMEOUT|DOWN (?:[0-9a-fA-F]{2}){1,512}|RX (?:[0-9a-fA-F]{2}){61}")
NAS = {b"IGNORED", b"REPLY", b"ATTACHED", b"DETACHED", b"REJECTED", b"FALSE_NETWORK", b"LOCAL_ERROR"}


def check(condition):
    """No incluir entradas ni argumentos de proceso en los errores."""
    if not condition:
        raise ValueError()


def local_command(command):
    """Restringe el cliente SSH al destino local sin tuneles ni configuracion externa."""
    check(command and Path(command[0]).name.lower() in ("ssh", "ssh.exe"))
    index = 1
    while index + 1 < len(command) and command[index] in ("-o", "-p", "-i"):
        option, value = command[index:index + 2]
        if option == "-o":
            check(re.fullmatch(r"BatchMode=yes|ConnectTimeout=[0-9]+|StrictHostKeyChecking=yes|UserKnownHostsFile=.+", value))
        elif option == "-p":
            check(value.isdecimal())
        index += 2
    check(index + 2 == len(command) and command[index] == "ubuntu@127.0.0.1")
    check(re.fullmatch(r"cd /tmp/[a-zA-Z0-9_-]+ && python3 -u station\.py", command[-1]))
    return [command[0], "-F", "none", "-T", "-o", "ClearAllForwardings=yes",
            "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", *command[1:]]


def receive(port, ready=False):
    """Tolera mensajes de arranque antes de READY y lecturas UART parciales."""
    deadline = time.monotonic() + (17 if ready else 6)
    pending = b""
    while time.monotonic() < deadline:
        pending += port.read_until(b"\n", 2048)
        check(len(pending) <= 2048)
        if pending.endswith(b"\n"):
            line = pending.rstrip(b"\r\n")
            pending = b""
            if line and (not ready or line == b"READY"):
                check(all(32 <= c <= 126 for c in line))
                return line
    raise TimeoutError()


def exchange(port, command):
    """Reenvia las respuestas de la placa en orden, sin generar acuses en PC."""
    if command == b"RESET":
        port.dtr = False
        port.rts = True
        time.sleep(0.15)
        port.reset_input_buffer()
        port.rts = False
        yield receive(port, ready=True)
        return
    wire = command + b"\n"
    check(port.write(wire) == len(wire))
    port.flush()
    answer = receive(port)
    if answer == b"LOCAL_ERROR":
        yield answer
        return
    if command == b"DATA":
        check(answer == b"BLOCKED" or re.fullmatch(rb"TX (?:[0-9a-fA-F]{2}){45}", answer))
    elif command.startswith(b"RX "):
        if answer != b"REJECTED":
            check(re.fullmatch(rb"TX (?:[0-9a-fA-F]{2}){61}", answer))
            yield answer
            answer = receive(port)
            check(answer in (b"DONE", b"LOCAL_ERROR"))
    elif command == b"TIMEOUT":
        check(answer == b"NOREPLY")
    else:
        check(answer.partition(b" ")[0] in NAS)
    yield answer


def record(stats, start, direction, line):
    """Solo conserva tipos ya validados y tiempos relativos al reinicio."""
    label = line.partition(b" ")[0].decode("ascii")
    counts = stats[direction]
    counts[label] = counts.get(label, 0) + 1
    stats["events"].append([direction, label, round((time.monotonic() - start) * 1000, 3)])


STAGES = "station reset pre attach bearer query silence server_query downlink board_reply server_ack done detach post complete".split()
FLAGS = "pass pre attached bearer query server_query downlink noreply rejected server_ack done released post".split()


def summary(row, index):
    """Selecciona unicamente indicadores de la estacion y clases de error conocidas."""
    check(row["case"] == CASES[index] and row["id"] == index + 1 and row["stage"] in STAGES)
    check(type(row["pass"]) is bool)
    safe = dict(id=index + 1, case=CASES[index], stage=row["stage"])
    for name in FLAGS:
        if name in row:
            check(type(row[name]) is bool)
            safe[name] = row[name]
    for name in ("other_gtp", "icmp", "ms"):
        if name in row:
            check(type(row[name]) in (int, float) and 0 <= row[name] < 1e9)
            safe[name] = row[name]
    if "error" in row:
        known = ("ValueError", "TimeoutError", "KeyError", "IndexError", "OSError",
                 "RuntimeError", "AssertionError", "ConnectionRefusedError", "BrokenPipeError")
        safe["error"] = row["error"] if row["error"] in known else "Other"
    return safe


def relay(port, process, report):
    """Relaciona cada ROW con sus medidas PC y valida el RESULT antes de aceptar."""
    rows = []
    stats = None
    while True:
        wire = process.stdout.readline(16384)
        check(wire.endswith(b"\n"))
        line = wire.rstrip(b"\r\n")
        if line.startswith(b"RESULT "):
            check(len(rows) == PLANNED and stats is None)
            passed = sum(row["pass"] for row in rows)
            check(json.loads(line[7:]) == {"planned": PLANNED, "trials": rows,
                                           "passed": passed, "pass": passed == PLANNED})
            process.stdin.close()
            check(not process.stdout.read(1))
            check(process.wait() == int(passed != PLANNED))
            report["pass"] = passed == PLANNED
            return
        check(len(rows) < PLANNED)
        if line.startswith(b"ROW "):
            row = json.loads(line[4:])
            item = summary(row, len(rows))
            if stats is None:
                check(not item["pass"])
            else:
                stats["elapsed_ms"] = round((time.monotonic() - start) * 1000, 3)
                item["pc"] = report.pop("pending")
                stats = None
            rows.append(row)
            report["trials"].append(item)
            report["passed"] += int(item["pass"])
            print(item["id"], item["case"], "PASS" if item["pass"] else "FAIL", item["stage"], flush=True)
            continue
        check(COMMAND.fullmatch(line))
        if line == b"RESET":
            check(stats is None)
            start = time.monotonic()
            stats = report["pending"] = dict(to_board={}, from_board={}, events=[])
        check(stats is not None)
        record(stats, start, "to_board", line)
        for answer in exchange(port, line):
            record(stats, start, "from_board", answer)
            process.stdin.write(answer + b"\n")
            process.stdin.flush()


def main():
    """Conserva intentos parciales si el transporte se interrumpe."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port")
    parser.add_argument("output", type=Path)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    report = {"planned": PLANNED, "passed": 0, "pass": False, "trials": []}
    try:
        import serial
        command = local_command(args.command)
        with serial.Serial(args.port, BAUD, timeout=0.25, write_timeout=2) as port:
            with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL) as process:
                try:
                    relay(port, process, report)
                finally:
                    if process.poll() is None:
                        process.kill()
    except Exception as exc:
        report["pass"] = False
        report["bridge_error"] = type(exc).__name__
        print("FAIL", report["bridge_error"], flush=True)
    finally:
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return int(not report["pass"])


if __name__ == "__main__":
    raise SystemExit(main())
