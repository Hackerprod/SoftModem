"""Banco offline para RRCConnectionSetupComplete con el perfil sintetico de placa_nas."""
import ctypes as c
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"


class Request(c.Structure):
    """Replica del ABI del serializador C."""
    _fields_ = [("imsi", c.c_char_p), ("transaction", c.c_uint8),
                ("plmn_index", c.c_uint8), ("eea_algorithms", c.c_uint8),
                ("eia_algorithms", c.c_uint8), ("pdn_pco", c.c_bool)]


def unique(path, pattern):
    """Rechaza cambios de formato o definiciones ambiguas sin volcar el contenido."""
    matches = re.findall(pattern, path.read_bytes(), re.M | re.S)
    if len(matches) != 1:
        raise ValueError("Definicion ausente o ambigua en " + path.name)
    return matches[0]


def extract():
    """Copia solo la estructura y la funcion sin enlazar una pila de red."""
    base = ROOT.parents[2] / "NoModem/components/lte_ue"
    struct = unique(base / "s3_lte_attach.h", rb"^struct s3_lte_attach_request \{.*?^\};")
    func = unique(base / "s3_lte_attach.c", rb"^int s3_lte_attach_setup_complete\(.*?^\}")
    (BUILD / "initial.c").write_bytes(b"\n".join([
        b"/* SPDX-License-Identifier: AGPL-3.0-or-later */",
        b"#include <errno.h>\n#include <stdint.h>\n#include <stdbool.h>\n#include <string.h>",
        struct, func, b""]))


def profile():
    """Lee unicamente el perfil y el vector sinteticos del banco."""
    lab = ROOT.parent / "placa_nas/main"
    identity = unique(lab / "main.c", rb'nas_ue_config_t\s+config\s*=\s*\{\s*"(\d{15})"')
    caps = unique(ROOT.parent / "nas_ue.c",
                  rb"CAPABILITY_EEA\s*=\s*(0x[\da-fA-F]+),\s*CAPABILITY_EIA\s*=\s*(0x[\da-fA-F]+)")
    fixture = unique(lab / "fixture.h", rb'NASLAB_ATTACH_OUT\[\]\s*=\s*"([\da-fA-F]{44})"')
    return identity, *(int(x, 16) for x in caps), bytes.fromhex(fixture.decode("ascii"))


def message(tx, index, nas):
    """Arma la referencia UPER a partir de los campos independientes."""
    fields = {"selectedPLMN-Identity": index, "dedicatedInfoNAS": nas}
    setup = {"rrc-TransactionIdentifier": tx,
             "criticalExtensions": ("c1", ("rrcConnectionSetupComplete-r8", fields))}
    return {"message": ("c1", ("rrcConnectionSetupComplete", setup))}


def verify():
    """Compara el vector conocido y verifica solo el transporte en el control PCO."""
    from pycrate_asn1dir import RRCLTE

    encode = c.CDLL(str(BUILD / "initial.dll")).s3_lte_attach_setup_complete
    encode.argtypes = [c.POINTER(Request), c.c_void_p, c.c_size_t]
    encode.restype = c.c_int
    obj = RRCLTE.EUTRA_RRC_Definitions.UL_DCCH_Message
    identity, eea, eia, fixture = profile()
    failures = 0
    for pco in (False, True):
        passed = 0
        for tx in range(4):
            for index in range(1, 7):
                req = Request(identity, tx, index, eea, eia, pco)
                buf = c.create_string_buffer(30)
                try:
                    n = encode(c.byref(req), buf, len(buf))
                    if n != (30 if pco else 25):
                        raise ValueError("Longitud RRC")
                    raw = buf.raw[:n]
                    obj.from_uper(raw)
                    decoded = obj.get_val()
                    nas = decoded["message"][1][1]["criticalExtensions"][1][1]["dedicatedInfoNAS"]
                    if pco and (len(nas) != 27 or nas == fixture):
                        raise ValueError("Control PCO")
                    expected = message(tx, index, nas if pco else fixture)
                    obj.set_val(expected)
                    if obj.to_uper() != raw or decoded != expected:
                        raise ValueError("Diferencia UPER")
                    passed += 1
                except Exception as exc:
                    # Los errores de pycrate pueden contener datos del perfil.
                    print("FAIL", tx, index, pco, type(exc).__name__)
                    failures += 1
        print("PCO" if pco else "NASLAB_ATTACH_OUT", f"{passed}/24")
    return int(failures != 0)


if __name__ == "__main__":
    if sys.argv[1:] == ["extract"]:
        extract()
    else:
        sys.exit(verify())
