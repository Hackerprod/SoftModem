"""Banco IPv4 UDP sintetico por UART. Uso: python peer.py COM4 results.json."""

import argparse
import json
import re
import secrets
import struct
import time
from pathlib import Path

BOARD = (bytes([10, 45, 0, 52]), 41000)
PC = (bytes([192, 0, 2, 1]), 42000)
TRIALS = 3
GAP = 0.080
BAUD = 115200


def checksum(data):
    """Complemento a uno con relleno para longitudes impares."""
    data += bytes(len(data) % 2)
    total = sum(word for word, in struct.iter_unpack("!H", data))
    while total >> 16:
        total = (total & 65535) + (total >> 16)
    return 65535 ^ total


def pseudo(src, dst, length):
    """Incluye las direcciones y la longitud del datagrama en la suma UDP."""
    return struct.pack("!4s4sBBH", src, dst, 0, 17, length)


def packet(payload, src=PC, dst=BOARD):
    """Construye el paquete sin usar interfaces de red del sistema."""
    length = 8 + len(payload)
    udp = struct.pack("!HHHH", src[1], dst[1], length, 0) + payload
    value = checksum(pseudo(src[0], dst[0], length) + udp) or 65535
    ip = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + length, 0, 0, 64, 17, 0, src[0], dst[0])
    return (ip[:10] + struct.pack("!H", checksum(ip)) + ip[12:] +
            udp[:6] + struct.pack("!H", value) + payload)


def unpack(raw, src=BOARD, dst=PC):
    """Limita el ensayo a IPv4 sin opciones ni fragmentos y exige ambas sumas."""
    if len(raw) < 28 or raw[0] != 0x45 or raw[9] != 17 or not raw[8]:
        raise ValueError("cabecera IPv4")
    if int.from_bytes(raw[6:8], "big") & 0xbfff:
        raise ValueError("fragmentacion o bit reservado")
    sport, dport, length, value = struct.unpack("!HHHH", raw[20:28])
    if (raw[12:16], sport) != src or (raw[16:20], dport) != dst:
        raise ValueError("tupla inesperada")
    if int.from_bytes(raw[2:4], "big") != len(raw) or length != len(raw) - 20:
        raise ValueError("longitud")
    if checksum(raw[:20]):
        raise ValueError("suma IPv4")
    if not value:
        raise ValueError("suma UDP ausente")
    if checksum(pseudo(src[0], dst[0], length) + raw[20:]):
        raise ValueError("suma UDP")
    return raw[28:]


def replies(nonce, seen):
    """Mantiene el reto y usa una respuesta distinta para cada control."""
    for label in ("bad_ip", "bad_udp", "zero_udp", "valid"):
        token = secrets.token_bytes(16)
        if token in seen:
            raise ValueError("token PC repetido")
        seen.add(token)
        raw = bytearray(packet(b"R" + nonce + token))
        if label == "bad_ip":
            raw[10] ^= 1
        elif label == "bad_udp":
            raw[26] ^= 1 if raw[26:28] != b"\x01\x00" else 2
        elif label == "zero_udp":
            raw[26:28] = bytes(2)
        yield label, bytes(raw)


def trial(port, row, seen):
    """Reinicia por RTS y conserva solo tramas del ensayo y resumenes."""
    port.dtr = False
    port.rts = True
    time.sleep(0.15)
    port.reset_input_buffer()
    port.rts = False
    start = time.monotonic()
    expected = None
    ack = False
    pending = b""

    def elapsed():
        return round((time.monotonic() - start) * 1000, 3)

    while elapsed() < 20000:
        pending += port.read_until(b"\n", 512)
        if len(pending) > 1024:
            raise ValueError("linea UART excesiva")
        if not pending.endswith(b"\n"):
            continue
        line = pending.strip().decode("ascii", errors="replace")
        pending = b""
        if line.startswith("TX "):
            if not re.fullmatch(r"TX [a-fA-F0-9]+", line):
                raise ValueError("formato TX")
            raw = bytes.fromhex(line[3:])
            row["frames"].append(dict(ms=elapsed(), direction="TX", hex=raw.hex()))
            payload = unpack(raw)
            if expected is None:
                if len(payload) != 17 or payload[:1] != b"Q":
                    raise ValueError("reto Q")
                nonce = payload[1:]
                if nonce in seen:
                    raise ValueError("reto repetido")
                seen.add(nonce)
                for label, reply in replies(nonce, seen):
                    wire = b"RX " + reply.hex().encode("ascii") + b"\n"
                    sent = elapsed()
                    if port.write(wire) != len(wire):
                        raise IOError("escritura parcial")
                    port.flush()
                    row["frames"].append(dict(ms=sent, direction="RX", control=label, hex=reply.hex()))
                    if label == "valid":
                        expected = b"A" + reply[29:]
                    else:
                        time.sleep(GAP)
            elif ack or payload != expected:
                raise ValueError("confirmacion A incorrecta o duplicada")
            else:
                ack = True
                row["response_ms"] = round(elapsed() - row["frames"][-2]["ms"], 3)
        elif line.startswith(("IPLAB ", "NASLAB ")):
            key = line.split()[0]
            row.setdefault("summaries", []).append(line)
            pattern = ("IPLAB pre=1 active=1 post=1 PASS" if key == "IPLAB" else
                       r"NASLAB phases=7 checks=9 failures=0(?: [a-zA-Z_]+=[0-9]+)* PASS")
            if key in row or not re.fullmatch(pattern, line):
                raise ValueError("resumen invalido " + key)
            row[key] = elapsed()
        if ack and "IPLAB" in row and "NASLAB" in row:
            row["elapsed_ms"] = elapsed()
            row["pass"] = True
            return
    raise TimeoutError("faltan tramas o resumenes")


def main():
    """Registra todos los arranques aunque falle un intercambio."""
    import serial

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = dict(port=args.port, baud=BAUD, gap_ms=GAP * 1000, planned=TRIALS, trials=[])
    seen = set()
    for index in range(TRIALS):
        row = {"boot": index + 1, "pass": False, "frames": []}
        report["trials"].append(row)
        try:
            with serial.Serial(args.port, BAUD, timeout=0.25, write_timeout=2) as port:
                trial(port, row, seen)
        except (OSError, ValueError) as exc:
            row["error"] = str(exc)
        report["unique_tokens"] = len(seen)
        report["passed"] = sum(item["pass"] for item in report["trials"])
        report["pass"] = report["passed"] == TRIALS and len(seen) == 5 * TRIALS
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(index + 1, row.get("error", "PASS"), flush=True)
    return 0 if report["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
