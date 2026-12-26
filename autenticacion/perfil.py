"""Importa el CSV de SoftSIM de Monogoto sin mostrar claves y lo guarda cifrado para este usuario de Windows.

  python -B perfil.py importar RUTA.csv
  python -B perfil.py listar
"""
import argparse
import csv
import ctypes
import json
import os
import re
import sys
import zlib
from ctypes import wintypes
from pathlib import Path

COLUMNS = ["iccid 19 digits", "iccid 20 digits", "imsi 0", "msisdn", "ki", "opc"]
STORE = Path(os.environ.get("LOCALAPPDATA", "")) / "SKYNET" / "SoftSIM"


class ProfileError(ValueError):
    """El mensaje nunca incluye valores del perfil."""


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


def _dpapi(name, data):
    source = _Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char)))
    out = _Blob()
    call = getattr(ctypes.WinDLL("crypt32", use_last_error=True), name)
    if not call(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(out)):
        raise ProfileError("Windows no pudo cifrar o descifrar el perfil")
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        free = ctypes.WinDLL("kernel32").LocalFree
        free.argtypes = [ctypes.c_void_p]
        free(ctypes.cast(out.data, ctypes.c_void_p))


def luhn(digits):
    total = 0
    for i, digit in enumerate(reversed(digits)):
        value = int(digit) * (2 if i % 2 else 1)
        total += value - 9 if value > 9 else value
    return total % 10 == 0


def parse(text):
    rows = [r for r in csv.reader(text.splitlines()) if any(c.strip() for c in r)]
    if not rows or [c.strip().lower() for c in rows[0]] != COLUMNS:
        raise ProfileError("La cabecera no es la esperada de Monogoto")
    profiles = []
    for number, row in enumerate(rows[1:], 2):
        if len(row) != len(COLUMNS):
            raise ProfileError(f"Fila {number}: numero de columnas incorrecto")
        short, iccid, imsi, _, ki, opc = (c.strip() for c in row)
        if not re.fullmatch(r"[0-9]{19}", short) or not re.fullmatch(r"[0-9]{20}", iccid) or iccid[:19] != short:
            raise ProfileError(f"Fila {number}: ICCID incoherente")
        if not re.fullmatch(r"[0-9]{14,15}", imsi):
            raise ProfileError(f"Fila {number}: IMSI no valido")
        for name, key in (("ki", ki), ("opc", opc)):
            if not re.fullmatch(r"[0-9a-fA-F]{32}", key) or len(set(key.lower())) < 4:
                raise ProfileError(f"Fila {number}: {name} no valido")
        if ki.lower() == opc.lower():
            raise ProfileError(f"Fila {number}: ki y opc son iguales")
        profiles.append(dict(iccid=iccid, imsi=imsi, ki=ki.lower(), opc=opc.lower(),
                             luhn=luhn(iccid) or luhn(short)))
    if not profiles:
        raise ProfileError("El archivo no contiene perfiles")
    if len({p["iccid"] for p in profiles}) != len(profiles) or len({p["imsi"] for p in profiles}) != len(profiles):
        raise ProfileError("Hay SIM repetidas")
    return profiles


def tlv(profile):
    """Texto hexadecimal que aceptan los cargadores tipo Onomondo, con CRC32 final."""
    swap = lambda d: "".join(b + a for a, b in zip(d[::2], d[1::2]))
    imsi = profile["imsi"]
    odd = len(imsi) % 2
    body = ("9" if odd else "1") + imsi + ("" if odd else "f")
    encoded = (f"{len(body) // 2:02x}" + swap(body)).ljust(18, "f")
    fields = [(1, encoded), (2, swap(profile["iccid"])), (3, profile["opc"]), (4, profile["ki"])]
    text = "".join(f"{tag:02x}{len(value):02x}{value}" for tag, value in fields)
    return text + f"fe08{zlib.crc32(text.encode()):08x}"


def save(profile, folder=STORE):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / (profile["iccid"][-6:] + ".dpapi")
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(_dpapi("CryptProtectData", json.dumps(profile).encode()))
    os.replace(temporary, path)
    if load(path) != profile:
        raise ProfileError("El perfil guardado no coincide")
    return path


def load(path):
    return json.loads(_dpapi("CryptUnprotectData", Path(path).read_bytes()))


def summary(profile):
    note = "" if profile["luhn"] else ", digito de control del ICCID por confirmar"
    return f"SIM ...{profile['iccid'][-4:]}, red {profile['imsi'][:5]}, ki y opc presentes{note}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("importar").add_argument("csv", type=Path)
    commands.add_parser("listar")
    args = parser.parse_args()
    try:
        if args.command == "importar":
            for profile in parse(args.csv.read_text(encoding="utf-8-sig")):
                save(profile)
                print("Guardada:", summary(profile))
            print("Borra el CSV original y su copia en Descargas.")
        else:
            for path in sorted(STORE.glob("*.dpapi")):
                print(summary(load(path)))
    except (ProfileError, OSError, UnicodeDecodeError) as error:
        sys.exit(f"Error: {error if isinstance(error, ProfileError) else type(error).__name__}")


if __name__ == "__main__":
    main()
