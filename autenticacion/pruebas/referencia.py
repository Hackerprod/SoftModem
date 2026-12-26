"""Segunda implementacion (Milenage y anexo C.2 de TS 33.102) para comparar con aka.c. Solo claves publicas de prueba."""
import random
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPENSSL = shutil.which("openssl") or r"C:\Program Files\Git\mingw64\bin\openssl.exe"
DELTA = 1 << 28


def aes(key, blocks):
    """Cifra muchos bloques de una vez con OpenSSL."""
    raw = subprocess.run([OPENSSL, "enc", "-aes-128-ecb", "-nopad", "-K", key.hex()], input=b"".join(blocks),
                         capture_output=True, check=True).stdout
    return [raw[i:i + 16] for i in range(0, len(raw), 16)]


def xor(*values):
    return bytes(__import__("functools").reduce(lambda a, b: a ^ b, column) for column in zip(*values))


def rotate(block, bits):
    return block[bits // 8:] + block[:bits // 8]


def milenage(k, opc, items):
    """items: (rand, sqn, amf). Devuelve (mac_a, mac_s, res, ck, ik, ak, ak_s)."""
    temp = aes(k, [xor(r, opc) for r, _, _ in items])
    blocks = []
    for t, (_, sqn, amf) in zip(temp, items):
        blocks.append(xor(t, rotate(xor((sqn + amf) * 2, opc), 64)))
        for bits, constant in ((0, 1), (32, 2), (64, 4), (96, 8)):
            blocks.append(xor(rotate(xor(t, opc), bits), bytes(15) + bytes([constant])))
    out = [xor(b, opc) for b in aes(k, blocks)]
    result = []
    for i in range(0, len(out), 5):
        one, two, three, four, five = out[i:i + 5]
        result.append((one[:8], one[8:], two[8:], three, four, two[:6], five[:6]))
    return result


def official():
    for line in (HERE / "ts35208.txt").read_text().splitlines():
        if not line.startswith("#"):
            number, *values = line.split()
            yield number, [bytes.fromhex(v) for v in values]


def check():
    for number, (k, rand, sqn, amf, op, opc, f1, f1s, f2, f5, f3, f4, f5s) in official():
        assert xor(aes(k, [op])[0], op) == opc, number
        assert milenage(k, opc, [(rand, sqn, amf)])[0] == (f1, f1s, f2, f3, f4, f5, f5s), number


def scenario(seed=20261222, count=4000):
    """Retos aleatorios con saltos, desorden, repeticiones, manipulacion y reinicios."""
    rng = random.Random(seed)
    k, _, _, _, _, opc = next(official())[1][:6]
    slots, plan, history = [0] * 32, [], []
    for _ in range(count):
        kind = rng.random()
        top = max(slots)
        rand = rng.randbytes(16)
        if history and kind < .12:
            rand, seq, ind = rng.choice(history)
        else:
            ind = rng.randrange(32)
            seq = max(1, top + rng.choice([1, 1, 2, 40, -1, -3, -30, DELTA - 1, DELTA, DELTA + 1, DELTA * 5]))
            if seq >= 1 << 43:
                seq = top
        amf = b"\x00\x00" if rng.random() < .03 else b"\x80\x00"
        tamper = rng.random() < .05
        plan.append([rand, seq, ind, amf, tamper, rng.random() < .1])
        good = not tamper and amf[0] & 0x80 and not (seq > top and seq - top > DELTA) and seq > slots[ind]
        verdict = "MAC" if tamper else "NOEPS" if not amf[0] & 0x80 else "OK" if good else "SYNC"
        high = top << 5 | slots.index(top)
        plan[-1] += [verdict, high]
        if good:
            slots[ind] = seq
            history.append((rand, seq, ind))
    sqn = lambda v: v.to_bytes(6, "big")
    network = milenage(k, opc, [(p[0], sqn(p[1] << 5 | p[2]), p[3]) for p in plan])
    resync = milenage(k, opc, [(p[0], sqn(p[7]), bytes(2)) for p in plan])
    lines = [f"K {k.hex()} {opc.hex()}"]
    for (rand, seq, ind, amf, tamper, reopen, verdict, high), net, back in zip(plan, network, resync):
        autn = bytearray(xor(sqn(seq << 5 | ind), net[5]) + amf + net[0])
        if tamper:
            autn[rng.randrange(8, 16)] ^= 1 << rng.randrange(8)
        extra = "-"
        if verdict == "OK":
            extra = (net[2] + net[3] + net[4]).hex()
        elif verdict == "SYNC":
            extra = (xor(sqn(high), back[6]) + back[1]).hex()
        lines.append(f"{'R' if reopen else 'C'} {rand.hex()} {autn.hex()} {verdict} {extra}")
    return lines


if __name__ == "__main__":
    check()
    (HERE / "retos.txt").write_text("\n".join(scenario()) + "\n", newline="\n")
    print("PASS referencia: 20 juegos de TS 35.208")
