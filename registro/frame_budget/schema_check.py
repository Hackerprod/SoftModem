"""UPER cross-check on synthetic NAS messages only. Run after probar.cmd."""
import ctypes as c
import re
from pathlib import Path
from pycrate_asn1dir import RRCLTE


def check(data):
    """Compare the original encoder with the LTE ASN.1 schema, including padding."""
    expected = {"message": ("c1", ("ulInformationTransfer", {
        "criticalExtensions": ("c1", ("ulInformationTransfer-r8", {
            "dedicatedInfoType": ("dedicatedInfoNAS", data)}))}))}
    obj = RRCLTE.EUTRA_RRC_Definitions.UL_DCCH_Message
    obj.set_val(expected)
    encoded = obj.to_uper()
    buf = c.create_string_buffer(len(encoded))
    n = encode(data, len(data), buf, len(buf))
    if n != len(encoded) or buf.raw != encoded:
        raise ValueError("Encoding mismatch")
    obj.from_uper(buf.raw)
    if obj.get_val() != expected:
        raise ValueError("Decoding mismatch")
    return n


if __name__ == "__main__":
    root = Path(__file__).resolve().parent
    encode = c.CDLL(str(root / "build/frame.dll")).s3_lte_rrc_ul_information_transfer
    encode.argtypes = [c.c_char_p, c.c_size_t, c.c_void_p, c.c_size_t]
    fixture = (root.parent / "placa_nas/main/fixture.h").read_text(encoding="utf-8")
    outputs = re.findall(r'\{\s*(?:NULL|"[0-9a-fA-F]+")\s*,\s*"([0-9a-fA-F]*)"\s*\}', fixture)
    if len(outputs) != 6 or outputs[-1] or not all(outputs[:-1]):
        raise ValueError("Unexpected fixture")
    print("RRC bytes", [check(bytes.fromhex(x)) for x in outputs[:-1]])
    # Include both sides of the length determinant transition.
    for size in range(1, 130):
        check(bytes(range(size)))
    print("PASS: 5 fixture outputs, 129 synthetic lengths")
