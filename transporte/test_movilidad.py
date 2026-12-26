"""Ruta virtual con dos zonas que comparten un servidor persistente."""
import unittest
from contextlib import closing, ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

from transporte import (BATCH, CAPACITY, EVENT, PERIOD, body, confirm, database,
                        enqueue, event_id, pending, receive, sample)


def fifo(db):
    """Lee toda la cola con la clave guardada y los bytes originales."""
    return db.execute("SELECT id, data FROM events ORDER BY rowid").fetchall()


def expired(db):
    """Obtiene el registro de vencimientos sin depender del orden de escritura."""
    return {row[0] for row in db.execute("SELECT id FROM expired")}


class MovilidadTest(unittest.TestCase):
    def test_ruta(self):
        """Cruza los limites de capacidad con y sin vencimiento parcial."""
        self.assertEqual((CAPACITY, PERIOD), (128, 30))
        for total, losses in ((127, 0), (128, 0), (129, 1)):
            for stale in (0, 3):
                with self.subTest(total=total, stale=stale), TemporaryDirectory() as folder:
                    with ExitStack() as stack:
                        self.route(Path(folder), stack, total, losses, stale)

    def route(self, folder, stack, total, losses, stale):
        """Inicia en A sin pendientes y conserva el mismo servidor al cambiar de zona."""
        def open_db(name):
            """Cierra cada conexion antes de borrar los archivos temporales."""
            return stack.enter_context(closing(database(folder / name)))

        def restart(db, expected):
            """Comprueba ambos lados del cierre contra una referencia independiente."""
            self.assertEqual(fifo(db), expected)
            db.close()
            reopened = open_db("cliente.db")
            self.assertEqual(fifo(reopened), expected)
            return reopened

        client = open_db("cliente.db")
        server = open_db("servidor.db")
        self.assertEqual(fifo(client), [])
        generated = []
        dropped = []
        start = EVENT.unpack(sample(0))[2]

        # Sin cobertura solo avanza el reloj de captura.
        for index in range(total):
            data = sample(index)
            self.assertEqual(EVENT.unpack(data)[2], start + index * PERIOD)
            generated.append((event_id(data), data))
            if not enqueue(client, data):
                dropped.append(event_id(data))
            if index + 1 == total // 2:
                client = restart(client, generated)

        self.assertEqual(dropped, [key for key, _ in generated[total - losses:]])
        queue = generated[:total - losses]
        self.assertEqual(fifo(client), queue)
        self.assertEqual(fifo(server), [])

        # En B un 410 parcial conserva todos los elementos vigentes.
        cutoff = start + stale * PERIOD
        old = [key for key, _ in queue[:stale]]
        if stale:
            first = pending(client)
            reply = receive(server, first, cutoff)
            self.assertEqual(reply, (410, old))
            self.assertEqual(fifo(server), [])
            self.assertTrue(confirm(client, first, *reply))
            queue = queue[stale:]
            self.assertEqual(fifo(client), queue)

        # En B se pierde la respuesta despues del commit remoto.
        original = pending(client)
        wire = body(original)
        ack = receive(server, original, cutoff)
        self.assertEqual(ack, (200, [key for key, _ in queue[:BATCH]]))
        with closing(database(folder / "servidor.db")) as reader:
            self.assertEqual(fifo(reader), queue[:BATCH])
        client = restart(client, queue)
        self.assertEqual(expired(client), set(old))

        # De vuelta en A se reconstruye el envio desde disco.
        retry = pending(client)
        self.assertEqual(retry, original)
        self.assertEqual(body(retry), wire)
        repeated = receive(server, retry, cutoff)
        self.assertEqual(repeated, ack)
        self.assertEqual(fifo(server), queue[:BATCH])
        self.assertTrue(confirm(client, retry, *repeated))
        remaining = queue[BATCH:]
        self.assertEqual(fifo(client), remaining)
        self.assertTrue(confirm(client, original, *ack))
        self.assertEqual(fifo(client), remaining)
        self.assertFalse(confirm(client, pending(client), *ack))
        self.assertEqual(fifo(client), remaining)

        # Acota el vaciado para detectar falta de progreso sin bucles infinitos.
        for offset in range(0, len(remaining), BATCH):
            batch = pending(client)
            expected = remaining[offset:offset + BATCH]
            self.assertEqual(batch, [data for _, data in expected])
            reply = receive(server, batch, cutoff)
            self.assertEqual(reply, (200, [key for key, _ in expected]))
            self.assertTrue(confirm(client, batch, *reply))

        self.assertEqual(fifo(client), [])
        self.assertEqual(fifo(server), queue)
        self.assertEqual(expired(client), expired(server))
        self.assertEqual(expired(server), set(old))
        # Cada UUID debe aparecer exactamente una vez entre los tres destinos.
        outcomes = [key for key, _ in fifo(server)] + list(expired(server)) + dropped
        self.assertEqual(len(set(outcomes)), total)
        self.assertCountEqual(outcomes, [key for key, _ in generated])


if __name__ == "__main__":
    unittest.main()
