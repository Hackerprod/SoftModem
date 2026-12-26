"""Datos ficticios (red de prueba 001/01). No usa perfiles reales."""
import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import perfil

HEAD = "ICCID 19 digits,ICCID 20 digits,IMSI 0,MSISDN,ki,opc"
KI, OPC = "465b5ce8b199b49faa5f0a2ee238a6bc", "cd63cb71954a9f4e48a5994e37a02baf"
ROW = f"8900100000000000017,89001000000000000175,001010123456789,123,{KI},{OPC}"


class ProfileTest(unittest.TestCase):
    def test_valid(self):
        one, = perfil.parse(HEAD + "\n" + ROW + "\n")
        self.assertEqual((one["imsi"], one["ki"], one["opc"]), ("001010123456789", KI, OPC))
        text = perfil.tlv(one)
        self.assertTrue(text.startswith("0112" + "080910101032547698" + "0214" + "98000100000000001057" + "0320" + OPC))

    def test_rejects_without_leaking(self):
        bad = {"cabecera": ROW, "columnas": HEAD + "\n" + ROW + ",x", "ki": HEAD + "\n" + ROW.replace(KI, KI[:-1]),
               "vacia": HEAD + "\n" + ROW.replace(KI, "0" * 32), "iguales": HEAD + "\n" + ROW.replace(OPC, KI),
               "imsi": HEAD + "\n" + ROW.replace("001010123456789", "00101012345678x"),
               "iccid": HEAD + "\n" + ROW.replace("89001000000000000175", "89001000000000000999"),
               "repetida": HEAD + "\n" + ROW + "\n" + ROW, "sin filas": HEAD}
        for name, text in bad.items():
            with self.subTest(name), self.assertRaises(perfil.ProfileError) as caught:
                perfil.parse(text)
            self.assertIsNone(re.search(r"[0-9a-f]{8}", str(caught.exception)))

    def test_encrypted_store(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "sim.csv")
            source.write_text(HEAD + "\n" + ROW, encoding="utf-8")
            store, out = Path(folder, "store"), io.StringIO()
            real = perfil.save
            with patch.object(perfil, "save", lambda p: real(p, store)), contextlib.redirect_stdout(out), \
                    patch.object(sys, "argv", ["perfil.py", "importar", str(source)]):
                perfil.main()
            path, = store.iterdir()
            raw = path.read_bytes()
            for secret in (KI, OPC, "001010123456789"):
                self.assertNotIn(secret.encode(), raw)
                self.assertNotIn(secret, out.getvalue())
            self.assertEqual(perfil.load(path)["ki"], KI)


if __name__ == "__main__":
    unittest.main()
