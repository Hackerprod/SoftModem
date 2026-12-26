"""Estacion LTE de mentira, sin radio: une el cliente propio con un nucleo Open5GS real.

Habla S1AP y GTP-U por la interfaz local. Todo lo que valida la red lo decide Open5GS, no este archivo.
Solo Linux, con pycrate. Uso: python3 red.py [serie|fallos|trafico|todo]
"""
import json
import os
import re
import select
import signal
import socket
import struct
import subprocess
import sys
import time

from pycrate_asn1dir import S1AP

MME, ENB = ("127.0.0.2", 36412), "127.0.1.10"
PLMN, TAC, CELL = bytes.fromhex("00f110"), b"\0\1", 0x19B01
IMSI = "001010000000001"
K, OPC = "465b5ce8b199b49faa5f0a2ee238a6bc", "cd63cb71954a9f4e48a5994e37a02baf"  # TS 35.208, juego 1
APN = "go.mono"
MME_LOG, SMF_LOG = "/var/log/open5gs/mme.log", "/var/log/open5gs/smf.log"
HERE = os.path.dirname(os.path.abspath(__file__))
PDU = S1AP.S1AP_PDU_Descriptions.S1AP_PDU


class Client:
    """El modem propio, en su proceso. kill() equivale a cortar la corriente."""

    def __init__(self, state, imsi=IMSI, k=K, opc=OPC, apn=APN, plmn=PLMN):
        self.args = [os.path.join(HERE, "cliente"), state, imsi, k, opc, apn, plmn.hex()]
        self.transcript = []
        self.start()

    def start(self):
        self.process = subprocess.Popen(self.args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def kill(self):
        self.process.send_signal(signal.SIGKILL)
        self.process.wait()

    def order(self, line):
        self.process.stdin.write(line + "\n")
        self.process.stdin.flush()
        answer = self.process.stdout.readline().split()
        if not answer:
            raise RuntimeError("el cliente termino con %s" % self.process.wait())
        self.transcript.append((line, " ".join(answer)))
        return dict(field.split("=", 1) for field in answer[1:]) | {"event": answer[0]}


class Station:
    def __init__(self):
        self.s1 = socket.socket(socket.AF_INET, socket.SOCK_STREAM, 132)
        # sctp_sndrcvinfo con identificador de protocolo 18, S1AP
        self.s1.setsockopt(132, 10, struct.pack("=HHHxxIIIIIi", 0, 0, 0, socket.htonl(18), 0, 0, 0, 0, 0))
        self.s1.bind((ENB, 0))
        self.s1.connect(MME)
        self.gtp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.gtp.bind((ENB, 2152))
        self.ue_id = 0
        self.send("initiatingMessage", 17, "S1SetupRequest", [
            (59, "reject", "Global-ENB-ID", {"pLMNidentity": PLMN, "eNB-ID": ("macroENB-ID", (0x19B, 20))}),
            (60, "ignore", "ENBname", "lab"),
            (64, "reject", "SupportedTAs", [{"tAC": TAC, "broadcastPLMNs": [PLMN]}]),
            (137, "ignore", "PagingDRX", "v128")])
        name, _ = self.receive(5)
        assert name == "S1SetupResponse", name

    def send(self, kind, code, name, fields):
        PDU.set_val((kind, {"procedureCode": code, "criticality": "reject", "value": (name, {"protocolIEs": [
            {"id": i, "criticality": c, "value": (t, v)} for i, c, t, v in fields]})}))
        self.s1.sendall(PDU.to_aper())

    def receive(self, timeout):
        if not select.select([self.s1], [], [], timeout)[0]:
            return None, {}
        data = self.s1.recv(65535)
        if not data:
            raise RuntimeError("el MME cerro la conexion")
        PDU.from_aper(data)
        name, value = PDU.get_val()[1]["value"]
        return name, {ie["id"]: ie["value"][1] for ie in value["protocolIEs"]}


class Connection:
    """Una conexion de señalizacion, desde el primer mensaje hasta que la red la libera."""

    def __init__(self, station, client, tamper=None):
        self.station, self.client, self.tamper = station, client, tamper
        station.ue_id += 1
        self.enb_id, self.mme_id, self.kenb = station.ue_id, None, None
        self.peer = self.teid = None
        self.events, self.last, self.released = [], {}, False
        self.plain_reject = None
        self.location = [
            (100, "ignore", "EUTRAN-CGI", {"pLMNidentity": PLMN, "cell-ID": (CELL, 28)}),
            (67, "ignore", "TAI", {"pLMNidentity": PLMN, "tAC": TAC})]

    def uplink(self, pdu):
        if self.mme_id is None:
            self.station.send("initiatingMessage", 12, "InitialUEMessage", [
                (8, "reject", "ENB-UE-S1AP-ID", self.enb_id), (26, "reject", "NAS-PDU", pdu), self.location[1],
                self.location[0], (134, "ignore", "RRC-Establishment-Cause", "mo-Signalling")])
        else:
            self.station.send("initiatingMessage", 13, "UplinkNASTransport", [
                (0, "reject", "MME-UE-S1AP-ID", self.mme_id), (8, "reject", "ENB-UE-S1AP-ID", self.enb_id),
                (26, "reject", "NAS-PDU", pdu), *self.location])

    def deliver(self, pdu):
        """tamper decide que copias llegan al cliente: alterada, repetida, perdida."""
        if pdu[:2] == b"D":
            self.plain_reject = pdu[2]
        for copy in self.tamper(pdu, self) if self.tamper else [pdu]:
            self.last = self.client.order("DOWN " + copy.hex())
            self.events.append(self.last["event"])
            if self.last.get("out"):
                self.uplink(bytes.fromhex(self.last["out"]))

    def sent(self, prefix):
        return any(" out=" + prefix in answer for _, answer in self.client.transcript)

    def step(self, timeout):
        name, ies = self.station.receive(timeout)
        if name is None:
            return False
        if ies.get(8, self.enb_id) != self.enb_id:
            return True  # cola de una conexion anterior
        self.mme_id = ies.get(0, self.mme_id)
        if name == "DownlinkNASTransport":
            self.deliver(ies[26])
        elif name == "InitialContextSetupRequest":
            self.kenb = "%064x" % ies[73][0]
            item = ies[24][0]["value"][1]
            self.peer = socket.inet_ntoa(struct.pack("!I", item["transportLayerAddress"][0]))
            self.teid = item["gTP-TEID"]
            self.station.send("successfulOutcome", 9, "InitialContextSetupResponse", [
                (0, "ignore", "MME-UE-S1AP-ID", self.mme_id), (8, "ignore", "ENB-UE-S1AP-ID", self.enb_id),
                (51, "ignore", "E-RABSetupListCtxtSURes", [{"id": 50, "criticality": "ignore", "value": (
                    "E-RABSetupItemCtxtSURes", {"e-RAB-ID": item["e-RAB-ID"], "gTP-TEID": struct.pack("!I", self.enb_id),
                    "transportLayerAddress": (struct.unpack("!I", socket.inet_aton(ENB))[0], 32)})}])])
            self.deliver(item["nAS-PDU"])
        elif name == "UEContextReleaseCommand":
            kind, ids = ies[99]
            if kind == "uE-S1AP-ID-pair" and ids["eNB-UE-S1AP-ID"] != self.enb_id:
                own, enb = False, ids["eNB-UE-S1AP-ID"]  # liberacion tardia de una conexion anterior
            else:
                own, enb = True, self.enb_id
            self.station.send("successfulOutcome", 23, "UEContextReleaseComplete", [
                (0, "ignore", "MME-UE-S1AP-ID", ids["mME-UE-S1AP-ID"] if kind == "uE-S1AP-ID-pair" else ids),
                (8, "ignore", "ENB-UE-S1AP-ID", enb)])
            self.released |= own
        return True

    def attach(self, timeout=10):
        self.uplink(bytes.fromhex(self.client.order("ATTACH")["out"]))
        end = time.time() + timeout
        while time.time() < end and not self.released and "REJECTED" not in self.events:
            if "ATTACHED" in self.events:
                return True
            self.step(max(0.01, end - time.time()))
        return "ATTACHED" in self.events

    def drain(self, seconds):
        end = time.time() + seconds
        while time.time() < end and not self.released:
            self.step(max(0.01, end - time.time()))

    def detach(self):
        self.uplink(bytes.fromhex(self.client.order("DETACH")["out"]))
        self.drain(5)
        return self.released

    def lose_radio(self):
        """La estacion avisa de que el equipo desaparecio."""
        self.station.send("initiatingMessage", 18, "UEContextReleaseRequest", [
            (0, "reject", "MME-UE-S1AP-ID", self.mme_id), (8, "reject", "ENB-UE-S1AP-ID", self.enb_id),
            (2, "ignore", "Cause", ("radioNetwork", "radio-connection-with-ue-lost"))])
        self.drain(5)

    def send_ip(self, packet):
        self.station.gtp.sendto(struct.pack("!BBH", 0x30, 0xFF, len(packet)) + self.teid + packet, (self.peer, 2152))

    def receive_ip(self, timeout):
        while select.select([self.station.gtp], [], [], timeout)[0]:
            data = self.station.gtp.recv(65535)
            if data[1] == 0xFF and struct.unpack("!I", data[4:8])[0] == self.enb_id:
                return data[8 + (4 if data[0] & 7 else 0):]
        return None

    def ping(self, target="10.45.0.1"):
        def checksum(data):
            total = sum(struct.unpack("!%dH" % (len(data) // 2), data))
            total = (total >> 16) + (total & 0xFFFF)
            return ~(total + (total >> 16)) & 0xFFFF
        body = struct.pack("!HH", self.enb_id & 0xFFFF, 1) + os.urandom(32)
        icmp = struct.pack("!BBH", 8, 0, checksum(b"\x08\0\0\0" + body)) + body
        head = struct.pack("!BBHHHBBH4s4s", 0x45, 0, 20 + len(icmp), self.enb_id & 0xFFFF, 0, 64, 1, 0,
                           socket.inet_aton(self.last["ip"]), socket.inet_aton(target))
        self.send_ip(head[:10] + struct.pack("!H", checksum(head)) + head[12:] + icmp)
        answer = self.receive_ip(3)
        return bool(answer) and answer[9] == 1 and answer[20] == 0 and answer[24:] == body


def log_since(path, offset):
    with open(path, errors="replace") as f:
        f.seek(offset)
        return re.sub(r"\x1b\[[0-9;]*m", "", f.read())


def clean(state):
    for copy in (0, 1):
        if os.path.exists("%s.%d" % (state, copy)):
            os.remove("%s.%d" % (state, copy))


def database(script):
    done = subprocess.run(["mongosh", "--quiet", "open5gs", "--eval", script], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


def series(total=50, restart_every=5):
    """Cincuenta altas seguidas con datos. Diez cortes de corriente; bajas alternas, limpias y por perdida."""
    state = "/tmp/sqn-serie"
    clean(state)
    station, client, rows, start = Station(), Client(state), [], time.monotonic()
    clock = lambda: int((time.monotonic() - start) * 1000) + 1
    times = []
    for number in range(1, total + 1):
        restarted = recovered = None
        if number % restart_every == 0:
            restarted = clock()
            client.kill()
            client.start()
        mme, smf = os.path.getsize(MME_LOG), os.path.getsize(SMF_LOG)
        began = time.monotonic()
        link = Connection(station, client)
        ok = link.attach()
        times.append((time.monotonic() - began) * 1000)
        ue, core = None, None
        if ok:
            same_key = link.last["kenb"] == link.kenb
            data = link.ping()
            ok = same_key and data
            ue = {"sesion": int(link.last["guti"][14:], 16), "ip": link.last["ip"]}
            recovered = clock() if restarted else None
        time.sleep(0.1)
        # Lado del nucleo, solo desde sus registros.
        complete = "Attach complete" in log_since(MME_LOG, mme)
        tmsi = re.findall(r"M_TMSI:0x([0-9a-f]+)", log_since(MME_LOG, mme))
        address = re.findall(r"IPv4\[([\d.]+)\]", log_since(SMF_LOG, smf))
        if complete and tmsi and address:
            core = {"sesion": int(tmsi[-1], 16), "ip": address[-1]}
        rows.append({"id": number, "estado": "alta" if ok and complete else "fallo", "ue": ue, "nucleo": core,
                     "reinicio_ms": restarted, "recuperacion_ms": recovered, "fin_ms": clock()})
        if not (ok and complete) and sum(r["estado"] == "fallo" for r in rows) < 4:
            print("intento", number, link.events, link.last, "complete", complete, file=sys.stderr)
        if not link.released and link.mme_id is not None:
            link.detach() if ok and number % 2 else link.lose_radio()
        time.sleep(0.05)
    times.sort()
    print("SERIE %d altas de %d, mediana %.0f ms, maximo %.0f ms" % (
        sum(r["estado"] == "alta" for r in rows), total, times[total // 2], times[-1]))
    with open("/tmp/serie.json", "w") as f:
        json.dump({"origen": "laboratorio", "cliente": "propio", "intentos": rows}, f)
    with open("/tmp/transcripcion.txt", "w") as f:
        # Hasta la primera baja: alta completa desde contador vacio, para repetirla sin red.
        for order, answer in client.transcript[:0] or first_transcript(station):
            f.write(order + "\n" + answer + "\n")
    return all(r["estado"] == "alta" for r in rows)


def first_transcript(station):
    state = "/tmp/sqn-transcripcion"
    clean(state)
    client = Client(state)
    link = Connection(station, client)
    assert link.attach()
    link.detach()
    client.kill()
    return client.transcript


def check(name, value, detail=""):
    print(("PASS " if value else "FALLO ") + name + (" " + str(detail) if detail else ""))
    return bool(value)


def failures():
    """Red hostil, averias y rechazos. Cada caso usa su propio contador."""
    station, results = Station(), []

    def run(name, expected, tamper=None, before=None, after=None, state=None, timeout=8, **options):
        path = state or "/tmp/sqn-fallo"
        if not state:
            clean(path)
        if before:
            before()
        client = Client(path, **options)
        link = Connection(station, client, tamper)
        attached = link.attach(timeout)
        value = expected(link, attached)
        if attached and value:
            value = link.ping() and link.last["kenb"] == link.kenb
        results.append(check(name, value, "%s causa=%s esm=%s" % (link.events, link.last.get("cause"), link.last.get("esm"))))
        if not link.released and link.mme_id is not None:
            link.lose_radio()
        client.kill()
        if after:
            after()

    good = lambda link, attached: attached

    def altered(kind):
        def tamper(pdu, link):
            broken = bytearray(pdu)
            broken[-1] ^= 1
            return [bytes(broken), pdu] if pdu[0] >> 4 == kind else [pdu]
        return tamper

    def plain(pdu, link):
        # Orden de seguridad sin proteger y, ya dentro, un alta y un rechazo falsificados en claro.
        if pdu[0] >> 4 == 2:
            return [bytes.fromhex("074411"), bytes.fromhex("0755 03"), pdu]
        return [pdu]

    def downgrade(pdu, link):
        if pdu[0] >> 4 != 3:
            return [pdu]
        weak = bytearray(pdu)
        weak[8] &= 0x70
        return [bytes(weak)]

    def late(pdu, link):
        # Se pierde la primera aceptacion: la red debe repetirla.
        if pdu[0] >> 4 == 2 and not getattr(link, "dropped", False) and len(pdu) > 40:
            link.dropped = True
            return []
        return [pdu]

    run("alta de control", good)
    run("mensajes cifrados con un bit alterado antes del bueno", lambda l, a: a and "IGNORED" in l.events, altered(2))
    # TS 33.401 7.2.4.4: una orden de seguridad que no verifica se rechaza y el alta se abandona.
    run("orden de seguridad con un bit alterado: la rechaza", lambda l, a: not a and l.sent("075f18"), altered(3), timeout=4)
    run("cada mensaje cifrado repetido", lambda l, a: a and "IGNORED" in l.events,
        lambda pdu, link: [pdu, pdu] if pdu[0] >> 4 == 2 else [pdu])
    run("reto de autenticacion repetido", good, lambda pdu, link: [pdu, pdu] if pdu[:2] == b"R" else [pdu])
    run("rechazo y peticion de identidad falsificados en claro", lambda l, a: a and l.events.count("IGNORED") >= 2, plain)
    run("orden de seguridad rebajada a sin integridad", lambda l, a: not a and l.sent("075f17"), downgrade, timeout=4)
    run("aceptacion perdida y repetida por la red", good, late, timeout=25)
    run("SIM desconocida", lambda l, a: not a and l.last.get("event") == "REJECTED", imsi="001010000000999")
    # Open5GS rechaza aqui en claro con la seguridad ya activa. TS 24.301 4.4.4.2 manda ignorarlo: el alta
    # termina porque la red libera la conexion.
    run("APN no contratado", lambda l, a: not a and l.last.get("event") == "IGNORED" and l.plain_reject and l.released,
        apn="ajeno.mono")
    run("clave distinta en la red: causa 20", lambda l, a: not a and l.last.get("sim") == "2",
        opc="00000000000000000000000000000001", timeout=4)
    # La SIM ya vio contadores altos y la red vuelve atras: tiene que resincronizar con AUTS.
    state = "/tmp/sqn-resincronia"
    clean(state)
    run("alta previa a la resincronizacion", good, state=state)
    # Mismo indice que el contador inicial, 1000 mod 32 = 8: con otro indice seria valido segun TS 33.102 C.2.
    # 07 5c 15 es Authentication Failure con causa 21: sin el, la prueba no habria ejercido nada.
    run("contador de la red atrasado: resincronizacion", lambda l, a: a and l.sent("075c15"), state=state,
        before=lambda: database('db.subscribers.updateOne({imsi:"%s"},{$set:{"security.sqn":NumberLong("8")}})' % IMSI))
    # Contador ilegible: el modulo se niega y no lo pone a cero por su cuenta.
    for copy in (0, 1):
        with open("%s.%d" % (state, copy), "wb") as f:
            f.write(b"\0" * 300)
    lost = subprocess.run([os.path.join(HERE, "cliente"), state, IMSI, K, OPC, APN, PLMN.hex()], input="ATTACH\n",
                          capture_output=True, text=True)
    results.append(check("contador destruido: no intenta el alta", lost.returncode == 3 and not lost.stdout))
    return all(results)


def traffic():
    """El kernel de Linux usa el modem propio como interfaz de red: TCP y TLS reales de extremo a extremo."""
    import fcntl
    state = "/tmp/sqn-trafico"
    clean(state)
    link = Connection(Station(), Client(state))
    assert link.attach()
    link.drain(0.3)
    run = lambda *args, **kw: subprocess.run(args, check=True, **kw)
    subprocess.run(["ip", "netns", "del", "equipo"], stderr=subprocess.DEVNULL)
    tun = os.open("/dev/net/tun", os.O_RDWR)
    fcntl.ioctl(tun, 0x400454CA, struct.pack("16sH14x", b"modem0", 0x1001))
    run("ip", "netns", "add", "equipo")
    run("ip", "link", "set", "modem0", "netns", "equipo")
    for order in (["addr", "add", link.last["ip"] + "/32", "dev", "modem0"], ["link", "set", "modem0", "up", "mtu", "1400"],
                  ["route", "add", "default", "dev", "modem0"]):
        run("ip", "-n", "equipo", *order)
    server = subprocess.Popen([sys.executable, os.path.join(HERE, "servidor.py")], stdout=subprocess.PIPE, text=True)
    server.stdout.readline()
    worker = subprocess.Popen(["ip", "netns", "exec", "equipo", sys.executable, os.path.join(HERE, "servidor.py"), "cliente"])
    up = down = 0
    while worker.poll() is None:
        ready = select.select([tun, link.station.gtp], [], [], 0.2)[0]
        if tun in ready:
            link.send_ip(os.read(tun, 2000))
            up += 1
        if link.station.gtp in ready:
            packet = link.receive_ip(0)
            if packet:
                os.write(tun, packet)
                down += 1
    server.kill()
    ok = check("20 envios HTTPS desde una pila TCP real", worker.returncode == 0, "paquetes %d/%d" % (up, down))
    link.detach()
    os.close(tun)
    subprocess.run(["ip", "netns", "del", "equipo"])
    return ok


if __name__ == "__main__":
    chosen = sys.argv[1] if len(sys.argv) > 1 else "todo"
    tests = {"serie": series, "fallos": failures, "trafico": traffic}
    passed = [test() for name, test in tests.items() if chosen in (name, "todo")]
    sys.exit(not all(passed))
