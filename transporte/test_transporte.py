"""Pruebas locales del contrato y los cortes de enlace."""
import json
import tempfile
import unittest
from pathlib import Path

import transporte as t


class TransportTest(unittest.TestCase):
    def db(self, path=":memory:"):
        """Cierra cada conexion antes de eliminar el directorio temporal."""
        db = t.database(path)
        self.addCleanup(db.close)
        return db

    def test_limits(self):
        queue = self.db()
        for i in range(128):
            self.assertTrue(t.enqueue(queue, t.sample(i)))
        self.assertFalse(t.enqueue(queue, t.sample(128)))
        batch = t.pending(queue)
        self.assertEqual(batch, list(map(t.sample, range(32))))
        events = json.loads(t.body(batch))["events"]
        self.assertEqual(len(events), 32)
        self.assertEqual(events[1]["capturedAt"], "2023-11-14T22:13:50Z")
        self.assertLessEqual(t.EVENT.size, 52)
        self.assertLessEqual(t.REPLY.size, 52)
        with self.assertRaises(ValueError):
            t.simulate("udp", t.Link(mtu=70))

    def test_restart_and_expiry(self):
        """Pierde el ACK tras el commit y reinicia ambos extremos."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        a, b = [Path(folder.name) / name for name in ("queue", "server")]
        client, server = self.db(a), self.db(b)
        for i in range(3):
            t.enqueue(client, t.sample(i))
        batch = t.pending(client)
        status, ids = t.receive(server, batch, 1700000030)
        self.assertEqual((status, ids), (410, [t.event_id(batch[0])]))
        self.assertEqual(t.count(server), 0)
        self.assertTrue(t.confirm(client, batch, status, ids))
        batch = t.pending(client)
        ack = t.receive(server, batch, 1700000030)
        self.assertEqual(ack[0], 200)
        client.close()
        server.close()
        client, server = self.db(a), self.db(b)
        self.assertEqual(t.count(client, True), 1)
        self.assertEqual(t.pending(client), batch)
        self.assertEqual(t.receive(server, batch, 1700000090), ack)
        self.assertEqual(t.count(server), 2)
        self.assertTrue(t.confirm(client, batch, *ack))
        self.assertEqual(t.pending(client), [])

    def test_partial_and_invalid(self):
        client = self.db()
        batch = [t.sample(i) for i in range(2)]
        for event in batch:
            t.enqueue(client, event)
        key = t.event_id(batch[1])
        for code, ids in [(500, [key]), (410, []), (200, None), (200, [key, key]),
                          (410, [key, t.event_id(t.sample(2))])]:
            self.assertFalse(t.confirm(client, batch, code, ids))
            self.assertEqual(t.pending(client), batch)
        self.assertTrue(t.confirm(client, batch, 200, [key]))
        self.assertEqual(t.pending(client), batch[:1])

    def test_rollback(self):
        """Un error de escritura cancela todo el lote antes de confirmar."""
        server = self.db()
        server.execute("CREATE TRIGGER fail BEFORE INSERT ON events WHEN "
                       "(SELECT count(*) FROM events)>0 BEGIN SELECT RAISE(ABORT,'io'); END")
        with self.assertRaises(t.sqlite3.IntegrityError):
            t.receive(server, [t.sample(1), t.sample(2)], 0)
        self.assertEqual(t.count(server), 0)

    def test_cuts(self):
        for profile, n in [(t.Link(), 20), (t.Link(up=4), 15)]:
            session = t.Session(profile)
            self.assertTrue(session.send(n))
            self.assertFalse(session.send(1, True))
            self.assertFalse(session.send())
        self.assertFalse(t.Session(t.Link()).request([t.sample(0)]))

    def test_loss_and_budget(self):
        result = t.simulate("udp", total=1, losses=(1,))
        self.assertEqual((result["persisted"], result["pending"], result["duplicates"]), (1, 0, 1))
        result = t.simulate("https")
        self.assertEqual((result["persisted"], result["pending"], result["dropped"]), (0, 128, 32))
        self.assertGreater(t.simulate("https", t.Link(160, 100, 180))["persisted"], 0)

    def test_asymmetric_mss(self):
        """El MSS anunciado al servidor es independiente del ascendente."""
        session = t.Session(t.Link())
        self.assertTrue(session.incoming_tcp(2048))
        self.assertEqual(session.used, 1)
        self.assertAlmostEqual(session.elapsed, 1.4)
        other = t.Session(t.Link(dl_mss=40))
        self.assertFalse(other.incoming_tcp(2048))
        for size in (1, 32):
            session = t.Session(t.Link())
            self.assertFalse(session.request(list(map(t.sample, range(size)))))
            self.assertEqual(session.stage, "POST")
        self.assertEqual(t.threshold((512, 2048, 80)), (29, 30))
        self.assertEqual(t.threshold((245, 700, 80)), (23, 24))
