# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita offline las capturas STEP sin abrir puertos ni modificar datos."""
import argparse
import base64
import json
from pathlib import Path
import zlib

ORDER = '2323'
IMAGE_SHA256 = 'b9fbfadf8eb6e34b17cd083117eb1a49e6799b8bc79135bc66af5e18ff6f0e15'


def need(condition, message):
    """Conserva cada veto como error explicito y estable."""
    if not condition:
        raise ValueError(message)


def number(raw, offset, width, signed=False):
    """Lee enteros little endian sin alterar los bytes fuente."""
    return int.from_bytes(raw[offset:offset + width], 'little', signed=signed)


def frame(text, size, label):
    """Valida base64 canonico, longitud y CRC antes de leer campos."""
    need(type(text) is str and text.isascii(), label + ': texto invalido')
    raw = base64.b64decode(text, validate=True)
    need(len(raw) == size and base64.b64encode(raw).decode('ascii') == text,
         label + ': base64 no canonico')
    need(zlib.crc32(raw[:-4]) == number(raw, len(raw) - 4, 4), label + ': CRC incorrecto')
    return raw


def read_frames(row):
    """Comprueba las rondas, cierres, copias y enlaces C1/F1/Y1."""
    need(type(row.get('mode')) is int and row['mode'] in (2, 3)
         and type(row.get('inv')) is int and row['inv'] in (0, 1), 'modo/inversion invalido')
    expected = {'coast': (48, 96, 72, 5), 'focal': (16, 32, 84, 7),
                'transport': (104, 208, 105, 3)}
    saved = {}
    for tag, (per_round, total, size, version) in expected.items():
        item = row.get(tag)
        need(isinstance(item, dict) and set(item) == {'packets', 'count', 'err'},
             tag + ': esquema invalido')
        need(type(item['count']) is int and item['count'] == per_round
             and type(item['err']) is int and item['err'] >= 0, tag + ': cierre invalido')
        need(isinstance(item['packets'], list) and len(item['packets']) == total,
             tag + ': rondas incompletas')
        decoded = [frame(text, size, tag) for text in item['packets']]
        for pos, raw in enumerate(decoded):
            turn, index = divmod(pos, per_round)
            head = (raw[0] == version + 128 * turn and
                    number(raw, 1, 2) == index if tag == 'transport' else
                    raw[:4] == bytes((version + 128 * turn, index, row['mode'], row['inv'])))
            need(head,
                 tag + ': orden/cabecera invalida')
            if turn:
                start = 8 if tag == 'focal' else 1
                need(raw[start:-4] == decoded[index][start:-4], tag + ': copias distintas')
        saved[tag] = decoded
    y1, c1, f1 = saved['transport'], saved['coast'], saved['focal']
    for j, raw in enumerate(c1[:48]):
        i = 8 + 2 * j
        positions = [i, i + 1, i + 104, i + 105]
        if j < 16:
            positions.extend((j // 2, 104 + j // 2))
        link = zlib.crc32(b''.join(y1[k][:-4] for k in positions))
        need(number(raw, 4, 4) == link, 'C1: enlace Y1 incorrecto')
        need(raw[67] < 64 and (j < 16 and j % 2 == 0 or not raw[67] & 15),
             'C1: estado reservado')
    for j, raw in enumerate(c1[48:]):
        need(raw[1:-4] == c1[j][1:-4], 'C1: copias distintas')
    for turn in range(2):
        for j in range(16):
            raw = f1[turn * 16 + j]
            link = zlib.crc32(b''.join(part[:-4] for part in c1[turn * 48 + 3 * j:turn * 48 + 3 * j + 3]))
            need(number(raw, 4, 4) == link, 'F1: enlace C1 incorrecto')
    need(row['focal']['err'] >= row['coast']['err'], 'F1 heredado contradice errores C1')
    return y1[:104], c1[:48], f1[:16]


def primary_row(i, raw_y, raw_c, status):
    """Clasifica solo el predicado temporal y deja 1/9 sin explicacion causal."""
    step = number(raw_y, 4, 4, signed=True)
    dt = number(raw_y, 20, 8, signed=True)
    offset = number(raw_y, 10, 8, signed=True)
    called = bool(raw_y[3] & 2 and raw_y[3] & 4)
    code = raw_c[64]
    need(code in (0, 1, 2, 3, 4, 5, 6, 7, 9), f'PH{i}: codigo reservado')
    need(0 <= status <= 9 if code == 0 else status == 10,
         f'PH{i}: estado C1 incompatible con codigo')
    mismatch = (step != (2 if i else 0), dt <= 0 if i else dt != 0)
    if called and code in (0, 2, 3, 4, 5, 6, 7):
        need(any(mismatch) == (code == 2), f'PH{i}: codigo y predicado temporal discrepan')
        if code == 2:
            need(status == 10, f'PH{i}: codigo temporal no corresponde a C1')
    cause = ('ambos' if mismatch[0] and mismatch[1] else
             'paso' if mismatch[0] else 'intervalo' if mismatch[1] else 'predicado superado')
    if code in (1, 9):
        cause = 'codigo 1/9 sin imputacion'
    elif not called:
        cause = 'fila no llamada; se conserva sin imputacion'
    return dict(ph=i, code=code, status=status, step=step, dt=dt, offset=offset,
                called=called, mismatch=list(mismatch), cause=cause)


def inspect(row):
    """Extrae ocho predicados primarios y cobertura secundaria sin inferir eficacia."""
    y1, c1, _ = read_frames(row)
    primary = []
    for i in range(8):
        raw_y, raw_c = y1[i], c1[16 + i]
        status = c1[2 * i][67] & 15
        primary.append(primary_row(i, raw_y, raw_c, status))

    identities = []
    for i in range(8, 104):
        j, side = divmod(i - 8, 2)
        raw_y = y1[i]
        raw_c = c1[j]
        route = 8 + 28 * side
        code, flags = raw_c[65 + side], raw_c[route + 27]
        witness = (c1[24 + (i - 8) // 4][64] >> (2 * ((i - 8) % 4))) & 3
        identity = j % 6 == 0
        phase = 2 * (row['mode'] - 2) + 4 * side
        order = int((j % 4 in (1, 2)) ^ bool(side) ^ bool(row['inv']))
        parity = ((j // 2) ^ (j // 4) ^ (row['mode'] - 2)) & 1
        treat = int((j >= 24) ^ bool(row['inv'])) if identity else 1
        a, b = code & 15, code >> 4
        called = bool(raw_y[3] & 2 and raw_y[3] & 4)
        prefix = bool(raw_y[3] & 8)
        valid = bool(called and not flags & 64 and (flags & 3) == (order + 2 * identity)
                     and raw_y[8] == raw_c[route + 24] == phase
                     and bool(raw_y[94] & 4) == bool(parity) and a < 10 and b < 10
                     and bool(a) == bool(b) == bool(raw_y[3] & 16)
                     and (witness in ((2, 3) if treat else (1,)) if b else witness == 0))
        identities.append(dict(ph=i, j=j, side=side, identity=identity, phase=phase,
                               order=order, parity=parity, treat=treat, witness=witness,
                               assigned=bool(a and b), prefix=prefix, valid=valid))
    idrows = [item for item in identities if item['identity']]
    return dict(primary=primary, timing_bad=[t["ph"] for t in primary if t["code"] == 2], identities=identities,
                identity_count=len(idrows), identity_valid=sum(x['valid'] for x in idrows),
                identity_double_assigned=sum(x['valid'] and x['assigned'] for x in idrows),
                closes={k: row[k]['err'] for k in ('coast', 'focal', 'transport')})


def audit(path):
    """Valida estructura global, preserva todas las filas y adjunta vetos por sesion."""
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    need(data.get('order') == ORDER and data.get('sha256') == IMAGE_SHA256,
         'order o sha256 de early.bin discrepante')
    rows = data.get('sessions')
    need(isinstance(rows, list) and len(rows) == 4, 'se requieren cuatro filas')
    report = []
    for i, mode in enumerate(ORDER):
        row = rows[i]
        need(row.get('index') == i + 1 and row.get('mode') == int(mode)
             and row.get('inv') == (0 if i < 2 else 1),
             f'sesion {i + 1}: orden incorrecto')
        if row.get('status') != 'recorded':
            report.append(dict(index=i + 1, mode=int(mode), status=row.get('status'),
                               result=None, veto='sesion fallida; datos preservados'))
            continue
        try:
            # El recolector base anade campos administrativos al cerrar cada intento.
            known = {'index', 'mode', 'inv', 'status', 'coast', 'focal', 'transport',
                     'check', 'plan', 'seconds', 'ph', 'trace', 'unexpected'}
            need(set(row) <= known and not row.get('unexpected') and
                 not row.get('ph') and not row.get('trace'), 'incidencia del lector STEP')
            need(row.get('check') is True and row.get('plan') == 2 and
                 type(row.get('seconds')) in (int, float) and 0 <= row['seconds'] < float('inf'),
                 'inicio o cronometraje de sesion no verificable')
            result = inspect(row)
            report.append(dict(index=i + 1, mode=int(mode), status=row['status'],
                               result=result, veto=None))
        except (ValueError, KeyError, TypeError) as exc:
            report.append(dict(index=i + 1, mode=int(mode), status=row.get('status'),
                               result=None, veto=str(exc)))
    return report


def main():
    """Ejecuta el diagnostico local y emite un informe JSON reproducible."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stepcheck_json')
    print(json.dumps(audit(parser.parse_args().stepcheck_json), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
