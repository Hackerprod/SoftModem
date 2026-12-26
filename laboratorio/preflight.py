"""Inventario pasivo. No ejecuta componentes del banco."""
import json
import os
from pathlib import Path
import stat
import sys


def comprobar(prueba):
    """La falta de acceso o de indicios no demuestra ausencia."""
    try:
        return "observado" if prueba() else "desconocido"
    except OSError:
        return "desconocido"


def inventario():
    """Separa los indicios locales del estado operativo del banco."""
    linux = sys.platform.startswith("linux")
    resultado = {"linux": linux}
    for grupo, programas in (
        ("nucleo", ("open5gs-mmed", "open5gs-hssd", "open5gs-sgwcd",
                    "open5gs-sgwud", "open5gs-smfd", "open5gs-upfd", "open5gs-pcrfd")),
        ("control", ("srsenb", "srsue")),
    ):
        resultado[grupo] = {}
        for nombre in programas:
            rutas = [Path(base) / nombre for base in ("/usr/bin", "/usr/local/bin", "/usr/sbin")]
            resultado[grupo][nombre] = comprobar(
                lambda: linux and any(p.is_file() and os.access(p, os.X_OK) for p in rutas))
    resultado["sctp"] = comprobar(lambda: linux and Path("/proc/net/sctp").is_dir())
    resultado["tun"] = comprobar(lambda: linux and stat.S_ISCHR(Path("/dev/net/tun").stat().st_mode))
    resultado["control"]["plugin_zmq"] = comprobar(lambda: linux and any(
        archivo.is_file() for base in ("/usr/lib", "/usr/local/lib", "/usr/lib64")
        for patron in ("libsrsran_rf_zmq.so*", "*-linux-gnu/libsrsran_rf_zmq.so*")
        for archivo in Path(base).glob(patron)))
    resultado["operacion"] = "desconocido"
    return resultado


if __name__ == "__main__":
    print(json.dumps(inventario(), indent=2))
