"""Casos sinteticos en memoria sin perfiles."""
import json
import unittest
from unittest.mock import patch

from evidencia import evaluar, objeto
from preflight import inventario


def muestra(total=50, reinicios=10):
    """Genera una serie con IP de documentacion reutilizable."""
    filas = []
    for i in range(1, total + 1):
        lado = dict(sesion=i, ip="192.0.2.1")
        filas.append(dict(id=i, estado="alta", ue=lado, nucleo=lado.copy(),
                          reinicio_ms=i * 10 - 2 if i <= reinicios else None,
                          recuperacion_ms=i * 10 - 1 if i <= reinicios else None,
                          fin_ms=i * 10))
    return dict(origen="sintetico", cliente="propio", intentos=filas)


class Banco(unittest.TestCase):
    def test_limites(self):
        self.assertFalse(evaluar(muestra(49))["umbrales"])
        self.assertFalse(evaluar(muestra(50, 9))["umbrales"])
        self.assertTrue(evaluar(muestra())["umbrales"])

    def test_separacion(self):
        for origen, cliente in (("sintetico", "propio"), ("laboratorio", "srsue"),
                                ("laboratorio", "propio")):
            r = evaluar(dict(muestra(), origen=origen, cliente=cliente))
            self.assertEqual(r["candidato_revision"], (origen, cliente) == ("laboratorio", "propio"))
            self.assertFalse(r["red_acreditada"])

    def test_cortes(self):
        for cambio in (dict(estado="fallo"), dict(ue=None), dict(recuperacion_ms=None),
                       dict(nucleo=dict(sesion=5, ip="192.0.2.2")),
                       dict(nucleo=dict(sesion=6, ip="192.0.2.1"))):
            d = muestra()
            d["intentos"][4].update(cambio)
            r = evaluar(d)
            self.assertEqual((r["racha"], r["reinicios"], r["fallos"]), (45, 5, 1))

    def test_retransmision(self):
        d = muestra(49)
        filas = d["intentos"]
        filas.append(filas[0].copy())
        self.assertEqual(evaluar(d)["racha"], 49)
        filas[-1]["estado"] = "fallo"
        self.assertRaises(ValueError, evaluar, d)

    def test_sesion_repetida(self):
        d = muestra()
        for lado in ("ue", "nucleo"):
            d["intentos"][-1][lado]["sesion"] = 1
        self.assertEqual(evaluar(d)["racha"], 0)

    def test_rechazo(self):
        for cambio in (dict(id=3), dict(extra=1), dict(reinicio_ms=True),
                       dict(recuperacion_ms=1), dict(fin_ms=0)):
            d = muestra()
            d["intentos"][0].update(cambio)
            self.assertRaises(ValueError, evaluar, d)
        self.assertRaises(ValueError, json.loads, '{"id":1,"id":2}', object_pairs_hook=objeto)

    @patch("preflight.sys.platform", "win32")
    def test_fuera_linux(self):
        r = inventario()
        self.assertFalse(r["linux"])
        self.assertEqual(r["tun"], "desconocido")
        self.assertEqual(r["control"]["plugin_zmq"], "desconocido")
