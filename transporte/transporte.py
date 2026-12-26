"""Experimento local con reloj virtual y dos almacenes independientes."""
import json
import sqlite3
import struct
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from math import ceil
from uuid import UUID

CAPACITY, BATCH, PERIOD = 128, 32, 30
EVENT = struct.Struct("!B16sIqqHHBH")
REPLY = struct.Struct("!H16s")
FIELDS = {200: "acceptedEventIds", 410: "expiredEventIds"}


def sample(index):
    """Genera una ruta ficticia en unidades enteras y UUID reproducibles."""
    return EVENT.pack(1, UUID(int=index, version=4).bytes, 1700000000 + PERIOD * index,
                      123456789 + index, -12345678901 + index, 4250, 9000, 9, 125)


def event_id(data):
    """Extrae el identificador que permanece estable durante los reintentos."""
    version, key, *_ = EVENT.unpack(data)
    if version != 1:
        raise ValueError("version")
    return str(UUID(bytes=key))


def body(batch):
    """Reproduce el formato decimal del firmware para las muestras de ensayo."""
    if not 1 <= len(batch) <= BATCH:
        raise ValueError("lote")
    rows = []
    for data in batch:
        _, _, stamp, lat, lon, speed, heading, sats, hdop = EVENT.unpack(data)
        utc = datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows.append('{"eventId":"%s","capturedAt":"%s","latitude":%.8f,"longitude":%.8f,'
                    '"speedKmh":%.17g,"headingDeg":%.17g,"satellites":%d,"hdop":%.17g}'
                    % (event_id(data), utc, lat / 1e8, lon / 1e8, speed / 100,
                       heading / 100, sats, hdop / 100))
    return ('{"schemaVersion":1,"events":[' + ','.join(rows) + ']}').encode()


def database(path=":memory:"):
    """Usa archivos temporales en pruebas de reinicio y memoria en los barridos."""
    db = sqlite3.connect(path)
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, data BLOB)")
        db.execute("CREATE TABLE IF NOT EXISTS expired(id TEXT PRIMARY KEY)")
    return db


def enqueue(db, data):
    """Conserva los pendientes mas antiguos cuando se llena la cola."""
    with db:
        return db.execute("INSERT OR IGNORE INTO events SELECT ?,? WHERE "
                          "(SELECT count(*) FROM events) < ?",
                          (event_id(data), data, CAPACITY)).rowcount


def pending(db, limit=BATCH):
    """Toma una copia FIFO para vincular la respuesta con su envio."""
    if not 1 <= limit <= BATCH:
        raise ValueError("limite")
    return [r[0] for r in db.execute("SELECT data FROM events ORDER BY rowid LIMIT ?", (limit,))]


def receive(server, batch, cutoff):
    """Confirma tras el commit y conserva el resultado original ante duplicados."""
    if not 1 <= len(batch) <= BATCH:
        raise ValueError("lote")
    ids = [event_id(data) for data in batch]
    expired = []
    with server:
        for key, data in zip(ids, batch):
            old = server.execute("SELECT data FROM events WHERE id=?", (key,)).fetchone()
            if old and old[0] != data:
                raise ValueError("conflicto de ID")
            if not old and EVENT.unpack(data)[2] < cutoff:
                expired.append(key)
        if expired:
            server.executemany("INSERT OR IGNORE INTO expired VALUES(?)", [(i,) for i in expired])
        else:
            server.executemany("INSERT OR IGNORE INTO events VALUES(?,?)", zip(ids, batch))
    return (410, expired) if expired else (200, ids)


def confirm(client, batch, status, ids):
    """Rechaza respuestas ambiguas antes de modificar la cola persistente."""
    if (status not in FIELDS or not isinstance(ids, list) or not ids
            or not all(isinstance(i, str) for i in ids) or len(set(ids)) != len(ids)
            or not set(ids) <= set(map(event_id, batch))):
        return False
    with client:
        if status == 410:
            client.executemany("INSERT OR IGNORE INTO expired VALUES(?)", [(i,) for i in ids])
        client.executemany("DELETE FROM events WHERE id=?", [(i,) for i in ids])
    return True


@dataclass(frozen=True)
class Link:
    """Presupuesto por sesion en paquetes y segundos."""
    mtu: int = 80
    packets: int = 20
    seconds: float = 60
    up: float = 1
    down: float = 0.2
    dl_mss: int = 1400

    def __post_init__(self):
        if self.mtu <= 40 or min(self.packets, self.seconds, self.up, self.down, self.dl_mss) <= 0:
            raise ValueError("enlace")


class Session:
    """Consume paquetes hasta el primer corte incluso en solicitudes fallidas."""
    def __init__(self, link):
        self.link = link
        self.used = self.elapsed = 0

    def send(self, count=1, down=False):
        """El paquete que completa el cupo puede salir pero no recibir respuesta."""
        for _ in range(count):
            if self.used >= self.link.packets or self.elapsed >= self.link.seconds:
                return False
            self.used += int(not down)
            self.elapsed += self.link.down if down else self.link.up
            if self.elapsed > self.link.seconds:
                self.elapsed = self.link.seconds
                return False
        return True

    def incoming_tcp(self, size):
        """Aproxima un ACK ascendente por cada dos segmentos recibidos."""
        segments = ceil(size / self.link.dl_mss)
        return all(self.send(min(2, segments - i), True) and self.send()
                   for i in range(0, segments, 2))

    def request(self, batch, flights=(512, 2048, 80)):
        """Modela TCP nuevo y vuelos TLS sin usar credenciales ni sockets."""
        mss = self.link.mtu - 40
        size = len(body(batch))
        headers = ("POST /gps/api/v1/telemetry HTTP/1.1\r\nHost: gps.invalid\r\n"
                   "Authorization: Bearer " + "x" * 43 + "\r\nContent-Type: application/json\r\n"
                   f"Content-Length: {size}\r\n\r\n")
        hello, server, finished = flights
        self.stage = "TCP"
        if not (self.send() and self.send(1, True) and self.send()):
            return False
        self.stage = "ClientHello"
        if not self.send(ceil(hello / mss)):
            return False
        self.stage = "servidor TLS"
        if not self.incoming_tcp(server):
            return False
        self.stage = "Finished"
        if not self.send(ceil(finished / mss)):
            return False
        self.stage = "POST"
        if not self.send(ceil((len(headers) + size + 22) / mss)):
            return False
        self.stage = "respuesta"
        return True


def threshold(flights):
    """Cuenta las subidas de una solicitud y del ACK final con tiempo suficiente."""
    session = Session(Link(packets=1000, seconds=2000))
    batch = [sample(0)]
    if not session.request(batch, flights):
        raise ValueError(session.stage)
    request_packets = session.used
    size = len(json.dumps({FIELDS[200]: [event_id(batch[0])]}, separators=(",", ":")))
    if not session.incoming_tcp(96 + size + 22):
        raise ValueError("respuesta")
    return request_packets, session.used


def count(db, expired=False):
    """Cuenta filas confirmadas en el almacen seleccionado."""
    sql = "SELECT count(*) FROM expired" if expired else "SELECT count(*) FROM events"
    return db.execute(sql).fetchone()[0]


def simulate(mode, link=Link(), total=160, backlog=0, losses=(), reconnect=5):
    """Inyecta perdidas de respuesta por numero de solicitud completada."""
    if mode not in ("udp", "https", "https1"):
        raise ValueError("modo")
    client, server = database(), database()
    try:
        now = attempts = sent = sessions = dropped = generated = duplicates = 0
        stop = (total - backlog) * PERIOD
        cutoff = EVENT.unpack(sample(0))[2]
        def capture_until(time):
            """Encola antes de liberar espacio por una respuesta en vuelo."""
            nonlocal generated, dropped
            while generated < total and (generated - backlog) * PERIOD <= time:
                dropped += 1 - enqueue(client, sample(generated))
                generated += 1

        while now < stop:
            capture_until(now)
            batch = pending(client, BATCH if mode == "https" else 1)
            if not batch:
                now = max(now, (generated - backlog) * PERIOD)
                continue
            if not sessions or mode != "udp" or session.used >= link.packets or now >= start + link.seconds:
                if sessions:
                    now += reconnect
                    if now >= stop:
                        break
                sessions += 1
                start = now
                session = Session(replace(link, seconds=min(stop - now, link.seconds)))
            session.elapsed = now - start
            before = session.used
            if mode == "udp":
                if EVENT.size > link.mtu - 28:
                    raise ValueError("datagrama demasiado grande")
                ready = session.send()
            else:
                ready = session.request(batch)
            ok = False
            if ready:
                attempts += 1
                prior = count(server)
                status, ids = receive(server, batch, cutoff)
                duplicates += len(ids) - count(server) + prior if status == 200 else 0
                if mode == "udp":
                    ack = REPLY.pack(status, UUID(ids[0]).bytes)
                    delivered = session.send(1, True)
                    code, raw = REPLY.unpack(ack)
                    status, ids = code, [str(UUID(bytes=raw))]
                else:
                    size = len(json.dumps({FIELDS[status]: ids}, separators=(",", ":")))
                    delivered = session.incoming_tcp(96 + size + 22)
                if delivered and attempts not in losses:
                    capture_until(start + session.elapsed)
                    ok = confirm(client, batch, status, ids)
            sent += session.used - before
            now = start + session.elapsed
            if not ok:
                now += 2
        # Incorpora capturas ocurridas antes de finalizar el ultimo intento.
        capture_until(stop)
        return dict(persisted=count(server), pending=count(client), dropped=dropped,
                    duplicates=duplicates, uplinks=sent, sessions=sessions)
    finally:
        client.close()
        server.close()


if __name__ == "__main__":
    # Compara enlaces de referencia con presupuestos hipoteticos propios.
    for profile in (Link(), Link(packets=8), Link(seconds=12, up=2),
                    Link(packets=100, seconds=180), Link(mtu=160, packets=100, seconds=180)):
        for protocol in ("udp", "https1", "https"):
            print(profile, protocol, simulate(protocol, profile, backlog=32, losses=(1, 4, 12)))
