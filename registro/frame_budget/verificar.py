"""Control offline de longitud RRC corta y espacio reservado para PDCP."""
import ctypes as ct
import errno
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
PROFILE, PDCP = 35, 5
GUARD = bytes(range(16))
encode = ct.CDLL(str(ROOT / "build/frame.dll")).s3_lte_rrc_ul_information_transfer
encode.argtypes = [ct.c_void_p, ct.c_size_t, ct.c_void_p, ct.c_size_t]
encode.restype = ct.c_int


def fixture():
    # Solo respuestas de NASLAB_PAIRS. No usar el attach inicial ni el cierre vacio.
    source = (ROOT / "../placa_nas/main/fixture.h").read_text(encoding="utf-8")
    body = source.split("NASLAB_PAIRS[] = {", 1)[1].split("};", 1)[0]
    pair = re.compile(r'\{\s*(NULL|"[0-9a-fA-F]+")\s*,\s*"([0-9a-fA-F]*)"\s*\}')
    rows = pair.findall(body)
    if pair.sub("", body).strip(", \r\n\t") or len(rows) != 6:
        raise ValueError("Formato inesperado de fixture")
    if [(a == "NULL", bool(b)) for a, b in rows] != (
            [(False, True)] * 4 + [(True, True), (False, False)]):
        raise ValueError("Secuencia inesperada de fixture")
    return [bytes.fromhex(b) for _, b in rows if b]


def oracle(nas):
    # TS 36.331 UL-DCCH c1, ulInformationTransfer, c1, r8, sin extension, NAS.
    if not 0 < len(nas) < 128:
        raise ValueError("Fuera del dominio de longitud corta")
    fields = ["0", "1001", "0", "00", "0", "00", f"{len(nas):08b}"]
    bits = "".join(fields) + "".join(f"{octet:08b}" for octet in nas)
    bits += "0" * (-len(bits) % 8)
    return int(bits, 2).to_bytes(len(bits) // 8, "big")


def check(nas, expected, capacity):
    # Comprobar entrada intacta, bordes, relleno y ausencia de escritura en error.
    src = ct.create_string_buffer(nas, len(nas))
    initial = b"\xa5" * capacity
    dst = ct.create_string_buffer(GUARD + initial + GUARD, capacity + 2 * len(GUARD))
    rc = encode(src, len(nas), ct.byref(dst, len(GUARD)), capacity)
    fits = capacity >= len(expected)
    content = expected + initial[len(expected):] if fits else initial
    return (rc == (len(expected) if fits else -errno.ENOSPC)
            and src.raw == nas and dst.raw == GUARD + content + GUARD)


def main():
    # Los dos ultimos casos solo modelan tamanos para APN de 8 y 9 octetos.
    cases = fixture()
    sizes = [len(oracle(case)) for case in cases]
    limits = [bytes(range(n)) for n in (32, 33)]
    exact, short, profile = [], [], []
    for case in cases + limits:
        expected = oracle(case)
        exact.append(check(case, expected, len(expected)))
        short.append(check(case, expected, len(expected) - 1))
        profile.append(check(case, expected, PROFILE))
    boundary = [len(oracle(case)) for case in limits]
    passed = (all(exact + short + profile) and max(sizes) <= PROFILE
              and boundary == [PROFILE, PROFILE + 1] and PROFILE + PDCP == 40)
    print("PASS" if passed else "FAIL", f"fixture={len(cases)} max_rrc={max(sizes)}",
          f"max_con_reserva={max(sizes)+PDCP} limites={boundary}",
          f"exacto={sum(exact)}/{len(exact)} ENOSPC={sum(short)}/{len(short)}",
          f"perfil_35_decisiones={sum(profile)}/{len(profile)}")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
