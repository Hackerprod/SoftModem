"""Estacion de prueba para Open5GS local y una placa enlazada por stdin y stdout."""

import ipaddress
import json
import re
import secrets
import select
import signal
import socket
import struct
import sys
import time

import peer
import red

CASES = ("ok", "ok", "ok", "silent", "wrong")
SERVER = ("10.45.0.1", 42000)
SERVER_IP = (socket.inet_aton(SERVER[0]), SERVER[1])
POOL = ipaddress.IPv4Network("10.45.0.0/16")
WAIT = 3.0


def require(condition):
    """No depender de assert para validar los controles."""
    if not condition:
        raise ValueError()


def expired(*_):
    """Acotar la espera de una linea aun si el puente envia solo una parte."""
    raise TimeoutError()


def exchange(command=None):
    """Cada orden espera una linea salvo el segundo mensaje espontaneo de la placa."""
    if command is not None:
        print(command, flush=True)
    signal.alarm(20 if command == "RESET" else 8)
    try:
        line = sys.stdin.buffer.readline(2048)
        require(line.endswith(b"\n"))
        return line.rstrip(b"\r\n").decode("ascii")
    finally:
        signal.alarm(0)


class Board:
    """Adaptador de red.Connection sin transcripcion ni claves de la placa."""

    def order(self, command):
        fields = exchange(command).split()
        event = fields[0]
        result = dict(field.split("=", 1) for field in fields[1:])
        require(len(result) == len(fields) - 1 and "kenb" not in result)
        if event in ("REPLY", "ATTACHED"):
            require(re.fullmatch(r"(?:[0-9a-fA-F]{2}){1,192}", result["out"]))
        else:
            require(event == "IGNORED" and "out" not in result)
        return dict(result, event=event)


def receive_gtp(link, silent, row):
    """El plazo total no se renueva al recibir ICMP ni paquetes de otros tuneles."""
    sock = link.station.gtp
    end = time.monotonic() + WAIT
    while True:
        left = end - time.monotonic()
        if left <= 0 or not select.select([sock], [], [], left)[0]:
            if silent:
                return None
            raise TimeoutError()
        data, origin = sock.recvfrom(65535)
        require(origin == (link.peer, 2152) and len(data) >= 8)
        flags, kind, length, tunnel = struct.unpack_from("!BBHI", data)
        require(length == len(data) - 8 and flags & 0xf8 == 0x30)
        if kind != 255 or tunnel != link.enb_id:
            row["other_gtp"] += 1
            continue
        # Admitir secuencia o N-PDU, sin extensiones de longitud variable.
        require(not flags & 4)
        offset = 12 if flags & 3 else 8
        require(len(data) >= offset + 20)
        raw = data[offset:]
        if silent:
            # Linux puede notificar puerto UDP cerrado con ICMP tipo 3 codigo 3.
            require(raw[0] == 0x45 and raw[9] == 1 and raw[20:22] == b"\x03\x03")
            require(len(raw) == int.from_bytes(raw[2:4], "big"))
            require(not peer.checksum(raw[:20]) and not peer.checksum(raw[20:]))
            row["icmp"] += 1
            continue
        return raw


def tx(line, board):
    """Validar origen dinamico, destino, longitudes y las dos sumas antes de inyectar."""
    require(re.fullmatch(r"TX [a-fA-F0-9]+", line))
    raw = bytes.fromhex(line[3:])
    return raw, peer.unpack(raw, board, SERVER_IP)


def server_receive(sock, source, expected):
    """Comprobar entrega real al socket del servidor y el contenido completo."""
    payload, origin = sock.recvfrom(65535)
    require(origin == source and payload == expected)


def data(link, address, seen, row):
    """Un reto por arranque. Solo se confirma si ambos extremos ven los mismos bytes."""
    source = (str(address), 41000)
    board = (address.packed, source[1])
    row["stage"] = "query"
    raw, query = tx(exchange("DATA"), board)
    require(len(query) == 17 and query[:1] == b"Q" and query[1:] not in seen)
    seen.add(query[1:])
    row["query"] = True
    if row["case"] == "silent":
        row["stage"] = "silence"
        link.send_ip(raw)
        receive_gtp(link, True, row)
        require(exchange("TIMEOUT") == "NOREPLY")
        row["noreply"] = True
        return

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as server:
        row["stage"] = "server_query"
        server.bind(SERVER)
        server.settimeout(WAIT)
        link.send_ip(raw)
        server_receive(server, source, query)
        row["server_query"] = True
        nonce = query[1:]
        if row["case"] == "wrong":
            nonce = bytes([nonce[0] ^ 1]) + nonce[1:]
        token = secrets.token_bytes(16)
        require(token not in seen)
        seen.add(token)
        reply = b"R" + nonce + token
        row["stage"] = "downlink"
        require(server.sendto(reply, source) == len(reply))
        packet = receive_gtp(link, False, row)
        require(peer.unpack(packet, SERVER_IP, board) == reply)
        row["downlink"] = True
        row["stage"] = "board_reply"
        line = exchange("RX " + packet.hex())
        if row["case"] == "wrong":
            require(line == "REJECTED")
            row["rejected"] = True
            return
        raw, ack = tx(line, board)
        require(ack == b"A" + reply[1:])
        row["stage"] = "server_ack"
        link.send_ip(raw)
        server_receive(server, source, ack)
        row["server_ack"] = True
        row["stage"] = "done"
        require(exchange() == "DONE")
        row["done"] = True


def trial(station, seen, row):
    """Separar alta, datos y baja para conservar evidencia de fallas parciales."""
    row["stage"] = "reset"
    require(exchange("RESET") == "READY")
    row["stage"] = "pre"
    require(exchange("DATA") == "BLOCKED")
    row["pre"] = True
    link = red.Connection(station, Board())
    try:
        row["stage"] = "attach"
        require(link.attach() and link.last["event"] == "ATTACHED" and not link.released)
        row["attached"] = True
        row["stage"] = "bearer"
        address = ipaddress.IPv4Address(link.last["ip"])
        require(address in POOL and address not in (POOL.network_address, POOL.broadcast_address))
        require(str(address) != SERVER[0] and 5 <= int(link.last["bearer"]) <= 15)
        require(ipaddress.IPv4Address(link.peer).is_loopback)
        require(len(link.teid) == 4 and link.teid != bytes(4))
        row["bearer"] = True
        link.drain(0.3)
        require(not link.released)
        data(link, address, seen, row)
        row["stage"] = "detach"
        require(not link.released and link.detach())
        row["released"] = True
        row["stage"] = "post"
        require(exchange("DATA") == "BLOCKED")
        row["post"] = True
        row["stage"] = "complete"
        row["pass"] = True
    finally:
        if not link.released and link.mme_id is not None:
            link.lose_radio()


def main():
    """Un unico informe sin datos NAS, direcciones ni retos, incluso si falla el alta."""
    signal.signal(signal.SIGALRM, expired)
    rows, seen = [], set()
    station = None
    try:
        require(__debug__ and red.PLMN == bytes.fromhex("00f110"))
        require(ipaddress.IPv4Address(red.MME[0]).is_loopback and ipaddress.IPv4Address(red.ENB).is_loopback)
        station = red.Station()
    except Exception as exc:
        failure = type(exc).__name__
    for index, case in enumerate(CASES, 1):
        row = {"id": index, "case": case, "pass": False, "other_gtp": 0, "icmp": 0}
        rows.append(row)
        if station is None:
            row.update(stage="station", error=failure)
            print('ROW ' + json.dumps(row), flush=True)
            continue
        start = time.monotonic()
        try:
            trial(station, seen, row)
        except Exception as exc:
            row["error"] = type(exc).__name__
        row["ms"] = round((time.monotonic() - start) * 1000, 1)
        print('ROW ' + json.dumps(row, separators=(',', ':')), flush=True)
    passed = sum(row['pass'] for row in rows)
    result = {"planned": len(CASES), "passed": passed, "pass": passed == len(CASES), "trials": rows}
    print("RESULT " + json.dumps(result, separators=(",", ":")), flush=True)
    return int(not result["pass"])


if __name__ == "__main__":
    sys.exit(main())
