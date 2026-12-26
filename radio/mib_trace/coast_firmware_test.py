# SPDX-License-Identifier: AGPL-3.0-or-later
"""Banco de COAST para PC sin puerto, placa, registro fisico ni muestras de radio.

El calendario, las dos rutas de la aplicacion y los emisores son los generados.
Los servicios de placa, el resultado de SI y sus analizadores tienen dobles.
Las pruebas de dematch y turbo de TWIN se ejecutan en programas separados.
"""
import argparse
from collections import Counter
from hashlib import sha256
import math
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch
import zlib

from angle_firmware_test import check, packet, section
from make_confirm import encoded, source
from make_gap import once
import make_paced
import midpoint_firmware_test as midpoint
import paced_firmware_test as paced
from truth_layout_test import body
import twin_firmware_test as twin


HERE = Path(__file__).resolve().parent
BASE_TEST = 'c85843f5d79bd60cdbf6ef1c284807eb1f2366a590c36ea4496c36e8bbd31520'
(NORMAL, HOLES, EMPTY, SHORT, REVERSE, DAMAGE, OVER_CAL, OVER_OBS, PARTIAL,
 MASKS, LATE, BYTES, COUNTERS, GEOMETRY, ORIGIN, IDENTITY) = range(16)
CASES = range(16)
BLOCK = struct.Struct('<10H8B')


def frozen():
    """Verificar la procedencia del codigo compartido antes y despues del ensayo."""
    source(HERE / 'paced_firmware_test.py', BASE_TEST)
    source(HERE / 'COAST_WIRE.md', 'e590692985abc4ba055fa3258a3533fb382c2ef784abb350f9ef87f4d8aec8a7')
    paced.frozen()


def negative(build, paths):
    """Ninguna entrada invalida debe alterar las fuentes ni los dos destinos."""
    a, b, c, d = paths
    count = 0

    def reject(case):
        nonlocal count
        original = [p.read_bytes() for p in paths]
        try:
            build.stage(case)
        except ValueError:
            check(original == [p.read_bytes() for p in paths], 'Escritura tras rechazo')
            count += 1
            return
        raise ValueError('Generacion COAST acepto una entrada invalida')

    for case in ([], paths[:3], paths + [a], [b, a, c, d], [a, b, a, d], [a, b, c, b],
                 [a, b, c, c], [a, b, c, a.parent], [a, b, c, a.parent / 'falta' / 'out']):
        reject(case)
    for i, path in enumerate(paths):
        alias = a.parent / f'alias{i}'
        os.link(path, alias)
        reject([a, b, c, alias] if path != d else [a, b, alias, d])
    for path in (a, b):
        data = path.read_bytes()
        path.write_bytes(data + b' ')
        try:
            reject(paths)
        finally:
            path.write_bytes(data)
    for name in ('DUAL_SHA256', 'DUAL_DL_SHA256', 'COAST_SHA256', 'COAST_DL_SHA256'):
        with patch.object(build, name, '0' * 64):
            reject(paths)
    for name in ('PACED_SHA256', 'PACED_DL_SHA256'):
        with patch.object(make_paced, name, '0' * 64):
            reject(paths)
    for name in ('paced', 'downlink'):
        with patch.object(make_paced, name, return_value='alterado'):
            reject(paths)
    original = build.fragment
    for name in ('coast_types_fw.inc', 'coast_pair_fw.inc', 'coast_wire_fw.inc'):
        with patch.object(build, 'fragment', lambda f: original(f) + (' ' if f == name else '')):
            reject(paths)
    print('PASS COAST rechazos sin escritura', count, flush=True)


def generate(root, tmp):
    """Generar bajo TEMP en dos modos, sin escribir en los directorios de preparacion."""
    import make_coast as build

    paths = [tmp / name for name in ('dual.c', 'dual-dl.c', 'app_main.c', 'dl_rar.c')]
    a, b, c, d = paths
    for path in (a, b):
        path.write_bytes((root / path.name).read_bytes())
    base = source(root / 'paced' / c.name, make_paced.PACED_SHA256)
    dl = source(root / 'paced' / d.name, make_paced.PACED_DL_SHA256)
    for options in ([], ['-O']):
        for p in (c, d):
            p.write_bytes(b'pendiente')
        subprocess.run([sys.executable, '-B', *options, HERE / 'make_coast.py', *paths],
                       cwd=tmp, check=True)
        app = source(c, build.COAST_SHA256)
        check(c.read_bytes() == encoded(app), 'Codificacion inesperada de la aplicacion')
        check(d.read_bytes() == encoded(dl), 'Cambio del PHY respecto a PACED')
        for p in (c, d):
            copy = root / 'coast' / p.name
            if copy.is_file():
                check(copy.read_bytes() == p.read_bytes(), 'Difiere el preparado ' + p.name)
    for name in ('static bool capture(', 'static uint64_t projected_at(', 'static int follow_hz(',
                 'static void anchor_freeze(', 'static int anchor_schedule(',
                 'static bool y1_pack(', 'static bool y1_emit('):
        check(body(base, name) == body(app, name), 'Cambio ajeno al ensayo ' + name)
    for path in (c, d):
        print('COAST', path.name, sha256(path.read_bytes()).hexdigest(), flush=True)
    negative(build, paths)
    return app, dl


def transfer_program(root, tmp, app, dl, files):
    """Usar los cuerpos generados sin reescribir ni sustituir su logica de COAST."""
    original = source(HERE / 'twin_test_transfer.inc', midpoint.FROZEN['twin_test_transfer.inc'])
    program = section(original, '#ifdef NDEBUG', '/* Vigilar que la segunda pasada')
    program = once(program, 'PARTIAL, MASKS, LATE_SLOT, RUNS',
                   'PARTIAL, MASKS, LATE_SLOT, BYTES, COUNTERS, GEOMETRY, ORIGIN, IDENTITY, RUNS')
    output = section(program, '/* Reproducir el cierre corto', 'static uint32_t esp_rom_crc32_le(')
    waits = source(HERE / 'paced_test_wait.inc', paced.FROZEN['paced_test_wait.inc'])
    program = once(program, output, paced.configuration(root) + waits.replace('T1', 'C1') + '\n')
    constants = section(program, 'enum { us = 240,', 'struct sib1_info {')
    program = once(program, constants, midpoint.receiver(root, app) +
                   'enum { ESP_SDR_RAR_CRC_BYTES = 3 };\n')
    cfi = section(files['include/esp_sdr/dl_decode.h'], 'struct cfi_pair {', '\n};') + '\n};'
    program = once(program, 'struct cfi_pair { int value, control; };', cfi)
    # El doble del analizador exige el mismo largo que el resultado sintetico.
    # Una marca final permite rechazar relleno no nulo sin guardar el contenido.
    parser = body(original, 'static int probe_parse(')
    program = once(program, parser, '''
struct sib_stream { int pos; };
static int sib_read(struct sib_stream *s, const uint8_t *p, int bits, void *sink, void *ctx)
{
    assert(p && s && bits > 0 && bits <= 1024 && !sink && !ctx);
    s->pos = bits - (fault != BYTES);
    return bad_parse;
}
''')
    program = once(program, '    ++status_counts[bad_parse != 0];',
                   '    assert(!is_secondary);\n    ++status_counts[bad_parse != 0];')
    program = once(program, 'static int bad_prefix, bad_parse;',
                   'static int bad_prefix, bad_parse, is_secondary;')
    program = once(program, 'static void guards(void)\n{',
                   '#include "timing.inc"\nstatic void guards(void)\n{')
    program = once(program, '    memset(out, 0x36, k / 8);',
                   '    memset(out, 0x36, k / 8);\n    ++turbo_calls;')
    program = once(program, 'static int denied, allocs, stopped, rc_turbo;',
                   'static int denied, allocs, stopped, rc_turbo, turbo_calls;')
    program = once(program, '#include "application.inc"',
                   'static size_t pusch_arena_mark(void);\n'
                   '#define __attribute__(x) __declspec(noinline)\n#include "application.inc"')
    (tmp / 'transfer.c').write_text('/* SPDX-License-Identifier: AGPL-3.0-or-later */\n' +
                                   program + '#include "coast_test_fixture.inc"\n', encoding='utf8')
    (tmp / 'short.c').write_text('#define PACED_ALL_SHORT 1\n#include "transfer.c"\n',
                                 encoding='ascii')
    (tmp / 'handoff.inc').write_text(section(dl, '    /* Registrar la procedencia',
                                             '    if (smt && !quality->invalid'), encoding='utf8')
    code = body(app, 'static void discard(void *data')
    code += '''
static unsigned wipes[1024];
static void observe_wipe(void *p, size_t n)
{
    discard(p, n);
    assert(filled(p, n, 0));
    if (n < sizeof wipes / sizeof *wipes) ++wipes[n];
}
#define discard observe_wipe
'''
    code += body(app, 'static uint64_t projected_at(')
    code += section(dl, 'enum gap_index {', 'enum { COST_ACTIVE =')
    code += section(app, 'static int turn, first_turn,', 'static void inspect_si(')
    code += section(app, 'static int verdict(const struct cfi_pair *p)', 'extern void sched_save(void);')
    code += body(app, 'static bool probe_same(')
    uper = source(root / 'src/apps/cell_scan/main/sib_uper.h',
                  '1f1a1e4f6e01f10376845b0954f8231cf2e005ddf651a87cbb649be4b30795eb')
    code += body(uper, 'static int padding_or(')
    code += 'static struct { uint8_t payload[128]; } probe;\n'
    code += body(app, 'static int probe_parse(const uint8_t *data, int len)\n{')
    inspect = section(app, 'static void inspect_capture(', '/* Check known-good, truncated')
    inspect += section(app, 'static int late_arm(int i)', 'struct trace {')
    inspect += section(app, '/* SPAN conserva los 80', '/* Retain the existing aggregate')
    for name in ('static void read_cfi(', 'void coast_pair(', 'static bool coast_start(',
                 'static bool coast_first(', 'static bool coast_emit(', 'static void coast_report(',
                 'static void span_report(', 'static bool gain_valid(', 'static bool twin_source('):
        check((code + inspect).count(body(app, name)) == 1, 'El banco excluyo ' + name)
    (tmp / 'application.inc').write_text(code + 'enum { Y1_BYTES_TEST = 105 };\n'
                                      'static bool y1_pack(uint8_t *, int, unsigned);\n',
                                      encoding='utf8')
    (tmp / 'inspect.inc').write_text(inspect, encoding='utf8')
    # Conservar el reloj racional del banco auditado y variar los deltas entre filas.
    timing = source(HERE / 'midpoint_test_timing.inc', paced.FROZEN['midpoint_test_timing.inc'])
    timing = once(timing, 'uint8_t packet[Y1_BYTES]', 'uint8_t packet[Y1_BYTES_TEST]')
    timing = once(timing, '        if (index >= 0) {', '''        if (index < 0)
            offset = midpoint_limit - 13 * (i % 7);
        if (index >= 0) {''')
    timing = once(timing, '    *locked = trial->lock;', '''    if (timing_index < 0) {
        static const int delta[24] = {
            400,400,400,0,400,-24,400,7,400,400,28,400,
            -21,400,400,11,400,-13,400,5,400,400,0,18
        };
        int d = position < 8 ? 17 : fault == BYTES ? 0 : delta[(position-8) % 24];
        trial->lock = d != 400;
        trial->correction = trial->lock ? d : 0;
    }
    *locked = trial->lock;''')
    (tmp / 'timing.inc').write_text(timing, encoding='utf8')
    base = section(original, '/* Las dos ABI deben compartir', '/* Usar respuestas controladas')
    base = once(base, '    plan = 2;', '    plan = 2;\n    reset_pc();')
    (tmp / 'base_tests.inc').write_text(base, encoding='utf8')
    for name in ('coast_test_fixture.inc', 'coast_test_sweep.inc'):
        (tmp / name).write_text((HERE / name).read_text(encoding='ascii'), encoding='ascii')


def stimulus(i, mode, inv, case):
    """Construir el estimulo por indice, con historia causal independiente del ejecutable."""
    detected = {3: 0, 5: -24, 7: 7, 10: 28, 12: -21, 15: 11, 17: -13, 19: 5, 22: 0, 23: 18}
    delta = 17 if i < 8 else 0 if case == BYTES else detected.get((i-8) % 24)
    j, h = divmod(i - 8, 2)
    prior = next((detected[(k-8) % 24] for k in range(i-1, 7, -1)
                  if (k-8) % 24 in detected), None)
    identity = i >= 8 and j % 6 == 0
    apply = delta is None and prior is not None and not identity
    offset = 2850 - 13 * (i % 7)
    base = (offset * 8 + 62) // 125
    a = base + (delta or 0)
    b = base + prior if apply else a
    changed = a != b
    phase = 2*(mode-2) + 4*h
    reverse = (0, 1, 1, 0)[j % 4] ^ inv ^ h
    both = case != EMPTY and (case != HOLES or (i % 11 >= 2 and i not in (17, 23)))
    ga = both and (case != HOLES or not changed or i % 3 != 1)
    gb = both and (case != HOLES or not changed or i % 3 != 0)
    first = (9 if h else 8) if case == BYTES else i % 9 or 9
    second = ((2*i+1) % 9 or 9) if changed and case != IDENTITY else first
    return dict(a=a, b=b, ga=ga, gb=gb, ca=first if ga else 0, cb=second if gb else 0,
                phase=phase, rv=(0, 2, 3, 1)[phase//2], lock=delta is not None,
                cp=delta or 0, offset=offset, reverse=reverse, applied=apply, changed=changed,
                identity=identity, k=1024 if case == BYTES else 512)


def compact(i, x, case):
    """Empaquetar los dieciocho campos declarados sin consultar al emisor ni al lector."""
    ga, gb = x['ga'], x['gb']
    alt = case == GEOMETRY and x['changed']
    m = i + 250 * x['changed']
    rb, nr, cfi = (22 if alt else 5), 6, (2 + i % 2 if alt else 1)
    five_a = 1 if ga else i % 8
    five_b = (1 << (cfi-1)) if gb else i % 8
    ok_a, ok_b = 0 < x['ca'] < 9, 0 < x['cb'] < 9
    compare = (not x['changed'] and ga and gb) or (ok_a and ok_b)
    flags = x['reverse'] + 2*x['identity'] + 132*ok_b + 8*x['applied'] + 48*compare
    measures = (x['k'], 1860+m, 2100+m, 6100+m, 1420+m, 1530+m, 5500+m) if gb else (0,)*7
    description = (rb, nr, cfi, x['rv']) if gb else (0, 0, 0, 255)
    return BLOCK.pack(x['b'], *measures, 7+i if ga else 0, 7+m if gb else 0,
                      *description, x['phase'], five_a, five_b, flags)


def follow(trials, case):
    """Reconstruir el ajuste de A solo con los angulos de su propio historial."""
    def estimate(slots, previous):
        points = [(i-51)/1000 + values[i]*math.pi/1000 for i in slots if trials[i]['ga']
                  and not (case == MASKS and 10 <= i <= 13)]
        x = math.fsum(math.cos(a) for a in points)
        y = math.fsum(math.sin(a) for a in points)
        if math.hypot(x, y) <= 1e-9:
            return previous
        real = math.atan2(y, x)*1000/math.pi
        if real - previous > 1000:
            real -= 2000
        elif real - previous < -1000:
            real += 2000
        real = max(-1000, min(1000, real))
        return int(math.copysign(math.floor(abs(real)+0.5), real))

    values = [0]*8
    delta = estimate(range(8), 0)
    for i in range(8, 104, 2):
        hz = delta if i == 8 else estimate(range(i-8, i), values[-1])
        values.extend([hz, hz])
    return values, sum(x['ga'] for x in trials[:8]), delta


def check_y1(i, raw, mode, case, trials, anchor):
    """Contrastar el reloj de A, calidad, JOIN y FOLLOW incluso ante fallos exclusivos de B."""
    x = trials[i]
    step = 0 if i == 0 else 2 if i < 8 else 6
    if case == LATE and i in (14, 15):
        step = 10 if i == 14 else 2
    dt = step*4_800_000 + (trials[i-1]['offset'] - x['offset'] if i else 0)
    actual = struct.unpack_from('<Ibbqhq', raw, 4)
    check(actual == (step, x['phase'], x['rv'] if x['ga'] else -1, x['offset'], x['cp'], dt),
          f'Rejilla, delta, fase o RV de A PH{i} {actual}')
    g = x['ga']
    accepted = 0 < x['ca'] < 9 and not (case == MASKS and i == 13)
    trusted = g and not (case == MASKS and 10 <= i <= 13)
    status = (mode-2) + 6 + 8*x['lock'] + 16*g + 96*accepted + 128*(case == MASKS and i == 11)
    joined = i < 8 and i % 2 and g and trials[i-1]['ca'] == 9
    joint = int(i < 8) + 2*joined + 4*trusted + 8*(trusted and accepted) + 16*(i >= 8)
    check((raw[3], raw[28]) == (status, joint), f'Estado A o JOIN PH{i}')
    hz, count, delta = anchor
    expected = (hz[i], count, delta) if i >= 8 else (0, 0, 0)
    check(struct.unpack_from('<hBh', raw, 55) == expected, f'Contaminacion de FOLLOW PH{i}')
    j = (i-8)//2
    assignment = 1 + 4*((j//2 % 2) ^ (j//4 % 2) ^ (mode-2))
    if case == MASKS and i == 13:
        return
    q = (5, 6, 1, x['k'], 768, 864, 420+i, 530+i, 612+i, 731+i, 860+i, i-51, 0)
    check(struct.unpack_from('<13h', raw, 29) == (q if g else (0,)*13), f'Calidad de A PH{i}')
    smt = (i >= 8, i >= 8, 0, 768, 864, 1420+i, 1530+i, 1860+i, 40, 10 if i < 8 else 12)
    check(struct.unpack_from('<10H', raw, 60) == (smt if g else (i >= 8,) + (0,)*9),
          f'SMT de A PH{i}')
    span = (1100+i, 2100+i, 3300+i, 6100+i, 4400+i, 2, 5500+i, assignment+18, 22, 20, 10, 0, 24, 24)
    if i < 8:
        span = (0,)*14
    elif not g:
        span = (0,)*7 + (assignment,) + (0,)*6
    check(struct.unpack_from('<7H7B', raw, 80) == span, f'SPAN de A PH{i}')


def expected_faults(case):
    """Asignar un veto a cada inyeccion y conservar las filas sanas que la rodean."""
    return {
        REVERSE: {103}, DAMAGE: set(range(8, 45)), MASKS: set(range(10, 14)),
        LATE: {14, 15}, BYTES: set(range(8, 104)), COUNTERS: set(range(8, 38)),
        ORIGIN: {103}, IDENTITY: {8, 9, 10, 11, 12, 13, 15, 18},
    }.get(case, set())


def read_c1(raw, version, j, mode, inv, case, trials, y1, coverage):
    """Comprobar el enlace CRC32 sobre los cuerpos de ambas copias y la calibracion."""
    i = 8 + 2*j
    chain = b''.join(y1[r, k][:-4] for r in (0, 1) for k in (i, i+1))
    if j < 16:
        chain += y1[0, j//2][:-4] + y1[1, j//2][:-4]
    check(struct.unpack_from('<BBBBI', raw) == (version, j, mode, inv, zlib.crc32(chain)),
          f'Cabecera o enlace C1 en pareja {j}')
    clip = 257 + 33*(j//2) if j < 16 and trials[j//2]['ga'] else 0
    check(raw[64] == (clip >> (8*(j%2))) & 255, f'Recorte de calibracion {j}')
    cal = trials[j//2]['ca'] if j < 16 and not j % 2 else 0
    check(raw[67] & 207 == cal, f'Estado de calibracion o bits reservados {j}')
    for h in (0, 1):
        k = i + h
        x = trials[k]
        block = raw[8+28*h:36+28*h]
        flags, codes = block[-1], raw[65+h]
        fault = k in expected_faults(case)
        check(bool(flags & 64) == fault, f'Veto de fila PH{k} flags={flags} estado={codes:#x}')
        check((codes & 15) <= 10 and (codes >> 4) <= 10, f'Nibble reservado PH{k}')
        if case not in (ORIGIN, REVERSE):
            arena = (mode == 2) and (x['ga'] or x['gb'])
            check(bool(raw[67] & (16 << h)) == arena, f'Origen de reserva PH{k}')
        if fault:
            if case in (COUNTERS, DAMAGE):
                check(codes == 160+x['ca'], f'Fallo B mal atribuido PH{k} {codes:#x}')
            if case == BYTES:
                check(flags & 48 == 16 and codes == x['ca'] + 16*x['cb'],
                      f'No detecto el byte incluido el CRC PH{k}')
                coverage['bytes'] += 1
            if case in (DAMAGE, MASKS) and k in (8, 9, 10, 11, 12):
                expected = {8: 2, 9: 17, 12: 8}.get(k, 1) if case == DAMAGE else {10: 2, 11: 17, 12: 8}[k]
                check(block[26 if case == DAMAGE else 25] == expected, f'Mascara PH{k}')
            coverage['veto'] += 1
        else:
            expected = compact(k, x, case)
            check(block == expected and codes == x['ca'] + 16*x['cb'],
                  f'Contenido C1 PH{k} {BLOCK.unpack(block)} {codes:#x} esperado '
                  f'{BLOCK.unpack(expected)} {x["ca"] + 16*x["cb"]:#x}')
            if version == 3:
                coverage['identidad'] += x['identity']
                coverage['cero'] += int(x['applied'] and not x['changed'])
                coverage['cambio'] += x['changed']
                coverage['sin_antecedente'] += int(k == 10 and case != BYTES)
                coverage['asignacion'+str(int(x['ga']))+str(int(x['gb']))] += 1


def interop(mode, inv, case, trials, c1, end, y1):
    """Probar ademas el lector sobre la salida C con totales de A calculados por separado."""
    import coast_wire
    import span_wire

    sweep = span_wire.Sweep(104)
    gap, mask = Counter(), Counter()
    row = dict(mode=mode, inv=inv, coast=dict(count=None, err=None, packets=[]),
               transport=sweep.transport, gap=gap, mask=mask)
    for i, x in enumerate(trials):
        five = 1 if x['ga'] else i % 8
        if case == MASKS:
            five = {10: 2, 12: 8}.get(i, five)
        mask[f'm0_{five}'] += 1
        if not x['ga']:
            continue
        code = x['ca']
        side = 'x' if code == 9 else 'a'
        gap['g'] += 1
        gap['x' if code == 9 else f'i{code}'] += 1
        if code < 9:
            gap['ub' if code <= 4 else 'ur'] += 1
        gap['cx' if code == 9 else 'cb' if code <= 4 else 'cr'] += 1
        gap[side+'e'] += 1632
        gap[side+'p'] += 1632
        gap[side+'z'] += 10 if i < 8 else 12
        gap[side+'c'] += 257 + 33*i if i < 8 else 7+i
    for line in (*c1, end):
        coast_wire.consume(row, line)
    for line in y1:
        sweep.add(line[3:])
    row.update(sweep.finish(104, 0))
    if case not in (NORMAL, HOLES, EMPTY, GEOMETRY):
        for repeat in range(1 if case == SHORT else 2):
            if repeat:
                row['coast']['err'] = 0
            try:
                coast_wire.admitted(row)
            except ValueError:
                continue
            raise ValueError(f'El lector acepto el caso {case} intento {repeat}')
        return False
    values = coast_wire.admitted(row)
    check(len(values) == 96, 'Faltan posiciones admitidas')
    for i, value in enumerate(values, 8):
        x = trials[i]
        check((value.i, value.a.start, value.b.start, value.a.code, value.b.code, value.applied,
               value.changed, value.b_first, value.identity) ==
              (i, x['a'], x['b'], x['ca'], x['cb'], x['applied'], x['changed'], x['reverse'],
               x['identity']), f'Desacuerdo con el lector PH{i}')
    return True


def verify(output, short):
    """Validar cada octeto transportado con el estimulo, incluyendo los intentos fallidos."""
    lines = iter(output.splitlines())
    coverage = Counter()
    for mode in (2, 3):
        for inv in (0, 1):
            for case in CASES:
                name = f'COAST modo {mode} inv {inv} caso {case}'
                check(next(lines) == f'RUN {mode} {inv} {case}'.encode(), f'Orden {name}')
                trials = [stimulus(i, mode, inv, case) for i in range(104)]
                anchor = follow(trials, case)
                size, count = (103, 0) if case == PARTIAL else (104, 48)
                missing = {OVER_CAL: 4, OVER_OBS: 21}.get(case)
                pairs = [(r, j) for r in (0, 1) for j in range(count)
                         if missing not in (8+2*j, 9+2*j, j//2 if j < 16 else -1)]
                c1 = [next(lines) for _ in pairs]
                end = next(lines)
                errors = len(expected_faults(case))
                errors += int(bool(errors))
                errors += {OVER_CAL: 6, OVER_OBS: 4, PARTIAL: 1}.get(case, 0)
                errors += len(c1) if short else int(case == SHORT)
                expected = f'C1END count={count} err={errors}'.encode()
                check(end == expected, f'Cierre {name} {end!r} esperado {expected!r}')
                y1, wire = {}, []
                for r, version in enumerate((3, 131)):
                    for i in range(size):
                        if i == missing:
                            continue
                        line = next(lines)
                        wire.append(line)
                        raw = packet(line, b'Y1 ', 105)
                        check(struct.unpack_from('<BH', raw) == (version, i), f'Orden Y1 {name}')
                        if r:
                            check(y1[0, i][1:-4] == raw[1:-4], f'Copias Y1 distintas PH{i}')
                        y1[r, i] = raw
                        check_y1(i, raw, mode, case, trials, anchor)
                err_y = (2 if missing is not None else 0) + (len(wire) if short else 0)
                check(next(lines) == f'Y1END count={size} err={err_y}'.encode(), f'Cierre Y1 {name}')
                first = {}
                for (r, j), line in zip(pairs, c1, strict=True):
                    raw = packet(line, b'C1 ', 72)
                    if r:
                        check(first[j] == raw[1:-4], f'Copias C1 distintas en pareja {j}')
                    else:
                        first[j] = raw[1:-4]
                    read_c1(raw, (3, 131)[r], j, mode, inv, case, trials, y1, coverage)
                if not short and case not in (OVER_CAL, OVER_OBS, PARTIAL):
                    admitted = interop(mode, inv, case, trials, c1, end, wire)
                    coverage['admitidos' if admitted else 'vetados'] += 1
                coverage['C1'] += len(c1)
                coverage['Y1'] += len(wire)
                coverage['pausas'] += 2*(count+size+1)
                coverage['errores_C1'] += errors
                coverage['errores_Y1'] += err_y
                coverage['barridos'] += 1
    check(next(lines) == b'PASS transferencia COAST', 'Falta cierre del banco')
    status = next(lines)
    check(status == b'PASS MIDPOINT adelanto=2850 transferencia=6656 reloj=2912 nominales=9567 offsets=2853'
          and next(lines, None) is None, f'Reloj incompleto {status!r}')
    check(coverage['barridos'] == 64 and coverage['pausas'] == 60*306 + 4*208 and
          coverage['C1'] == 60*96 - 4*6 and coverage['Y1'] == 64*208 - 4*6,
          'Cobertura de salida incompleta')
    check(coverage['bytes'] == 2*4*96 and all(coverage[name] for name in (
        'identidad', 'cero', 'cambio', 'sin_antecedente', 'asignacion00', 'asignacion01',
        'asignacion10', 'asignacion11')), 'Faltan escenarios de contraste')
    if not short:
        check(coverage['admitidos'] == 16 and coverage['vetados'] == 36, 'Cobertura del lector')
        print(status.decode('ascii'), flush=True)
    print('PASS COAST', 'escritura corta' if short else 'transferencia',
          ' '.join(f'{k}={v}' for k, v in sorted(coverage.items())), flush=True)


def main(root, asan):
    """Compilar en TEMP con ambas ABI y comprobar la igualdad de sus resultados."""
    frozen()
    with tempfile.TemporaryDirectory(prefix='coast-host-') as folder:
        tmp = Path(folder)
        app, dl = generate(root, tmp)
        files = twin.codec.codec_sources(root)
        print('Fuentes turbo', twin.codec.CODEC_HASH, flush=True)
        twin.rate_program(tmp, dl, files)
        twin.turbo_program(root, tmp, app, dl, files)
        transfer_program(root, tmp, app, dl, files)
        outputs = []
        for bits in (64, 32):
            print('MSVC', bits, 'ASan', asan, flush=True)
            rate, turbo, transfer, short = twin.build_run(
                tmp, bits, asan, ('rate', 'turbo', 'transfer', 'short'))
            check(rate.startswith(b'PASS dematch') and turbo.splitlines()[-2:] == [
                b'PASS SOLOARENA PHY sintetico en PC', b'PASS limpieza SI salidas=48'],
                'Cierre incompleto de la prueba del PHY')
            print(rate.decode('ascii').strip(), flush=True)
            print('\n'.join(turbo.decode('ascii').splitlines()), flush=True)
            verify(transfer, False)
            verify(short, True)
            # Los errores de impresion solo deben modificar los dos cierres.
            pattern = rb'((?:C1|Y1)END count=[0-9]+ err=)[0-9]+'
            check(re.sub(pattern, rb'\1', transfer) == re.sub(pattern, rb'\1', short),
                  'La impresion corta cambio el contenido o el orden de las filas')
            outputs.append((rate, turbo.replace(f'ABI {bits}'.encode(), b'ABI'), transfer, short))
        check(outputs[0] == outputs[1], 'La salida depende del ancho de puntero')
        frozen()
        print('PASS COAST PC transferencia SHA256', sha256(transfer).hexdigest(), flush=True)
        print('PASS COAST PC escritura corta SHA256', sha256(short).hexdigest(), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio de DUAL, PACED, SOLO, SOLOARENA y src')
    parser.add_argument('--asan', action='store_true', help='Comprobar memoria con MSVC ASan')
    args = parser.parse_args()
    main(args.root.resolve(), args.asan)
