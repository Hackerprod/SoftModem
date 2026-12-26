# SPDX-License-Identifier: AGPL-3.0-or-later
"""Banco C reproducible de FOCAL sin equipo, radio ni capturas.

La entrada sintetica se inyecta despues de SFBC. La decision de PCFICH,
los dos observadores, las rutas de COAST y los emisores provienen de la
imagen generada. Los servicios del dispositivo y la asignacion son dobles.
"""
import argparse
from collections import Counter
from hashlib import sha256
import os
from pathlib import Path
import re
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch
import zlib

import coast_firmware_test as coast
from angle_firmware_test import check, packet, section
import make_coast
import make_focal as build
from make_confirm import encoded, source
from make_gap import once
from make_solo import fragment
from truth_layout_test import body
import twin_firmware_test as twin


HERE = Path(__file__).resolve().parent
FROZEN = {
    'coast_firmware_test.py': 'e7489b865a9e097dd3bdd1dafd21c8f88459fc07895b34efa5c8415dbb8d31a7',
    'coast_test_fixture.inc': '35512504ec5b2fa2542148ed24dc62087a18e24e8f5e64c11904c4177612b056',
    'coast_test_sweep.inc': '9c4bd873379e60c120fb740c0e40cdc48f33315ecb7ab6db7e011dcf11a67de9',
}


def frozen():
    """Exigir el banco de COAST revisado y su cadena de dependencias."""
    for name, digest in FROZEN.items():
        source(HERE / name, digest)
    coast.frozen()


def generate(root, tmp):
    """Comprobar ambas fuentes en TEMP y cotejar las funciones que permanecen fijas."""
    paths = [tmp / f for f in ('dual.c', 'dual-dl.c', 'app_main.c', 'dl_rar.c')]
    src, dl, dst, phy = paths
    for file in (src, dl):
        file.write_bytes((root / file.name).read_bytes())
    before = make_coast.coast(source(src, build.DUAL_SHA256))
    original = make_coast.downlink(source(dl, build.DUAL_DL_SHA256))
    for options in ([], ['-O']):
        for path in (dst, phy):
            path.write_bytes(b'pendiente')
        subprocess.run([sys.executable, '-B', *options, HERE / 'make_focal.py', *paths],
                       cwd=tmp, check=True)
        app = source(dst, build.FOCAL_SHA256)
        current = source(phy, build.FOCAL_DL_SHA256)
        check(encoded(app) == dst.read_bytes() and encoded(current) == phy.read_bytes(),
              'Finales de linea inesperados')
    for name in ('static bool capture(', 'static int follow_hz(', 'static int anchor_schedule(',
                 'static void anchor_freeze(', 'static uint64_t projected_at(', 'static bool coast_start(',
                 'static void coast_pack(', 'static bool y1_pack(', 'static bool y1_emit('):
        check(body(before, name) == body(app, name), 'Cambio ajeno a la medida en ' + name)
    check(current.count('pcfich_from_symbol(') == original.count('pcfich_from_symbol(') and
          current.count('pcfich_from_grid(') == original.count('pcfich_from_grid('),
          'Se agrego otra operacion de PCFICH')
    for path in (dst, phy):
        print('FOCAL', path.name, sha256(path.read_bytes()).hexdigest(), flush=True)
    negative(paths)
    return app, current, original


def negative(paths):
    """Las entradas, huellas o rutas invalidas no pueden alterar ninguno de los destinos."""
    src, dl, dst, phy = paths
    count = 0

    def reject(values):
        nonlocal count
        before = [p.read_bytes() for p in paths]
        try:
            build.stage(values)
        except ValueError:
            check(before == [p.read_bytes() for p in paths], 'Escritura tras rechazo')
            count += 1
            return
        raise ValueError('Entrada no rechazada')

    for values in ([], paths[:-1], paths + [src], [dl, src, dst, phy], [src, dl, dl, phy],
                   [src, dl, dst, src], [src, dl, dst, dst], [src, dl, dst, src.parent],
                   [src, dl, dst, src.parent / 'falta' / 'out']):
        reject(values)
    for i, file in enumerate(paths):
        alias = src.parent / f'alias{i}'
        os.link(file, alias)
        reject([src, dl, dst, alias] if file != phy else [src, dl, alias, phy])
    for file in (src, dl):
        data = file.read_bytes()
        try:
            file.write_bytes(data + b' ')
            reject(paths)
        finally:
            file.write_bytes(data)
    for module, base in ((build, 'FOCAL'), (make_coast, 'COAST')):
        for suffix in ('_SHA256', '_DL_SHA256'):
            with patch.object(module, base + suffix, '0' * 64):
                reject(paths)
    for alias in ('types', 'phy', 'memory', 'wire'):
        with patch.object(build, 'fragment', lambda f: fragment(f) + (' ' if alias in f else '')):
            reject(paths)
    print('PASS FOCAL generador rechazos sin escritura', count, flush=True)


def exact(text, name):
    """Reutilizar un fragmento completo solo si aparece una vez en la fuente generada."""
    data = fragment(name)
    check(text.count(data) == 1, 'Fragmento distinto en la imagen ' + name)
    return data


def grid_program(tmp, app, dl, original):
    """Extraer las funciones y las ramas de la imagen sin invocar servicios de radio."""
    includes = '''
#ifdef NDEBUG
#error Se requieren todas las comprobaciones
#endif
#include <assert.h>
#include <limits.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
_Static_assert(sizeof(void *) * CHAR_BIT == HOST_BITS, "ABI inesperada");
enum { ANCHOR_CAL = 8, PHASE_CAPACITY = 104, TWIN_SLOTS = 96, burst_n = 16380 };
static int phase_count, si_used_cfi, anchor_run = 1, twin_active = 1;
static int esp_sdr_si_from_capture(const uint32_t *, int, int, int, uint8_t *, size_t);
'''
    types = exact(app, 'focal_types_fw.inc')
    check(types == exact(dl, 'focal_types_fw.inc'), 'Estado compartido distinto')
    model = exact(dl, 'focal_phy_fw.inc')
    model += body(original, 'static int pcfich_from_grid(').replace('pcfich_from_grid', 'coast_grid')
    model += body(dl, 'static int pcfich_from_grid(') + body(dl, 'static int pcfich_from_symbol(')
    branch = section(dl, '\tif (*cfi == 0) {', '\tconst int control_symbols =')
    primary = section(dl, '\tint cfi = 0;\n    focal_step(FOCAL_ARMED', '    if (ret != 1 || !cfi)')
    code = includes + body(app, 'static void discard(void *data') + types
    code += exact(app, 'focal_memory_fw.inc') + fragment('focal_test_grid.inc')
    code += fragment('focal_test_edges.inc')
    for name, text in [('grid.inc', model), ('branch.inc', branch),
                       ('primary.inc', primary), ('edges.c', code)]:
        (tmp / name).write_text(text, encoding='utf8')


def transfer_program(root, tmp, app, dl):
    """Conservar los emisores reales y adaptar solo los dobles y aserciones de PC."""
    coast.transfer_program(root, tmp, app, dl, twin.codec.codec_sources(root))
    # El banco anterior extrae desde inspect_capture. Se anteponen los observadores.
    fixture = (tmp / 'coast_test_fixture.inc').read_text(encoding='utf8')
    header = ('static int esp_sdr_si_from_capture(const uint32_t *, int, int, int, uint8_t *, size_t);\n'
              + exact(app, 'focal_types_fw.inc') + exact(app, 'focal_memory_fw.inc')
              + fragment('focal_test_grid.inc'))
    fixture = header + fixture
    marker = '    int g = has_grant(i, is_secondary) ? cfi_pc(i, is_secondary) : 0;'
    fixture = once(fixture, marker, marker + '''
    assert(focal_attempt.state == (i < 8 ? 0 : twin_active ? FOCAL_ARMED : FOCAL_BAD));
    const bool moved = is_secondary && displaced(i);
    const int wanted = g ? g : 1 + (i + moved) % 3;
    inputs_grid(i, wanted, moved);
    grant_pc = !!g;
    assert(primary_pc(sf, wanted) == grant_pc);
    assert(focal_attempt.state == (i < 8 ? 0 : twin_active ? FOCAL_DONE : FOCAL_BAD));''')
    for marker in ('    int order = i < 8 ?', '    assert(!twin_active && dual_on == 1'):
        fixture = once(fixture, marker, '    assert(!focal_attempt.state);\n' + marker)
    start = '    assert(!scratch_live && !join_soft && !opens++);'
    fixture = once(fixture, start, start + '''
    assert(!focal_fault && filled(focal_points, sizeof focal_points, 0));
    assert(filled(&focal_attempt, sizeof focal_attempt, 0));''')
    (tmp / 'coast_test_fixture.inc').write_text(fixture, encoding='utf8')
    program = (tmp / 'transfer.c').read_text(encoding='utf8')
    program = once(program, 'ticks < 2 * (pairs + rows + 1)',
                   'ticks < 2 * (pairs + rows + 1) + (pairs ? 33 : 1)')
    program = once(program, '    const int row = ticks - 2 * pairs - 1;', r'''
    const int f1 = ticks - 2 * pairs - 1;
    const int total = pairs ? 32 : 0;
    if (f1 < total) return "F1 %s\n";
    if (f1 == total) return "F1END count=%u err=%u\n";
    const int row = f1 - total - 1;''')
    marker = '    if (!strncmp(format, "Y1 ", 3)) assert(n + 1 == 145);'
    program = once(program, marker, marker + '''
    if (!strncmp(format, "F1 ", 3)) {
        assert(n + 1 == 101);
#ifdef FOCAL_NEGATIVE
        if (fault == HOLES && ticks == 114) return n - 1;
#endif
    }''')
    (tmp / 'transfer.c').write_text(program, encoding='utf8')
    (tmp / 'damage.c').write_text('#define FOCAL_NEGATIVE 1\n#include "transfer.c"\n', encoding='ascii')
    sweep = (tmp / 'coast_test_sweep.inc').read_text(encoding='utf8')
    sweep = once(sweep, '                assert(!coast_emit(48, 0) && !coast_emit(0, 2));',
                 '''                assert(!coast_emit(48, 0, NULL) && !coast_emit(0, 2, NULL));
                assert(!focal_emit(16, 0, 0) && !focal_emit(0, 2, 0));
                assert(!focal_pair_valid(-1) && !focal_pair_valid(96));
                assert(!focal_attempt.state && wipes[sizeof focal_points] == 1);
                if (fault == NORMAL || fault == EMPTY || fault == GEOMETRY || fault == HOLES) {
                    assert(!focal_fault);
                    for (int t = 0; t < 96; ++t) assert(focal_pair_valid(t));
                }
#ifdef FOCAL_NEGATIVE
                if (fault == NORMAL) focal_points[0][1][1] ^= 1;
                if (fault == EMPTY) focal_points[1][0][0] = 0;
                if (fault == GEOMETRY) focal_points[2][0][0] = 11;
#endif''')
    sweep = once(sweep, '                assert(!pending && ticks == (fault == PARTIAL ? 208 : 306));',
                 '''                assert(!pending && ticks == (fault == PARTIAL ? 209 : 339));
                assert(wipes[sizeof focal_points] == 2 && !focal_fault);
                assert(filled(focal_points, sizeof focal_points, 0));
                assert(filled(&focal_attempt, sizeof focal_attempt, 0));''')
    (tmp / 'coast_test_sweep.inc').write_text(sweep, encoding='utf8')
    inspect = (tmp / 'inspect.inc').read_text(encoding='utf8')
    check(inspect.count(exact(app, 'focal_wire_fw.inc')) == 1, 'El banco excluyo el emisor F1')



GOOD = (coast.NORMAL, coast.HOLES, coast.EMPTY, coast.GEOMETRY)


def measurement(i, secondary, trial, case, damaged):
    """Predecir por algebra de tres entradas y cuantizar el flotante de 32 bits."""
    if ((case == coast.DAMAGE and secondary and i in (17, 19, 20, 43)) or
            (case == coast.MASKS and not secondary and i == 13)):
        return bytes(5)
    moved = secondary and trial['changed']
    grant = trial['gb' if secondary else 'ga']
    cfi = 2 + i % 2 if case == coast.GEOMETRY and moved else 1
    if not grant:
        cfi = 1 + (i + moved) % 3
    top, other, last = 32 + i % 8, 1 + i % 7 + 9*moved, i % 3
    total = top + other + last

    def scaled(num):
        value, = struct.unpack('<f', struct.pack('<f', num / total))
        return int(value*10000 + 0.5)

    merit = scaled(2*top - total)
    gap = scaled(2*(top - max(other, last)))
    data = bytearray(struct.pack('<BhH', cfi | 8, merit, gap))
    if damaged:
        if case == coast.NORMAL and i == 8 and secondary:
            data[1] ^= 1
        if case == coast.EMPTY and i == 9 and not secondary:
            data[0] = 0
        if case == coast.GEOMETRY and i == 10 and not secondary:
            data[0] = 11
    return bytes(data)


def interop(mode, inv, case, trials, c1, f1, y1, damaged):
    """Entregar los paquetes C reales al lector sin consultar el firmware para los totales."""
    import coast_wire
    import focal_wire
    import span_wire

    sweep = span_wire.Sweep(104)
    gap, mask = Counter(), Counter()
    row = dict(mode=mode, inv=inv, coast=dict(count=None, err=None, packets=[]),
               focal=dict(count=None, err=None, packets=[]), transport=sweep.transport,
               gap=gap, mask=mask)
    for i, x in enumerate(trials):
        mask[f'm0_{1 if x["ga"] else i % 8}'] += 1
        code = x['ca']
        if not code:
            continue
        side = 'x' if code == 9 else 'a'
        gap['g'] += 1
        gap['x' if code == 9 else f'i{code}'] += 1
        if code < 9:
            gap['ub' if code <= 4 else 'ur'] += 1
        gap['cx' if code == 9 else 'cb' if code <= 4 else 'cr'] += 1
        for key, value in zip('epzc', (1632, 1632, 10 if i < 8 else 12,
                                     257 + 33*i if i < 8 else 7+i), strict=True):
            gap[side+key] += value
    for line in c1:
        coast_wire.consume(row, line)
    try:
        for line in f1:
            focal_wire.consume(row, line)
    except ValueError:
        if damaged:
            return
        raise
    check(not damaged, 'El lector acepto un veto exclusivo de F1')
    for line in y1:
        sweep.add(line[3:])
    row.update(sweep.finish(104, 0))
    values = focal_wire.unpack(row)
    check(len(values) == 96, 'Numero de posiciones incorrecto en la interoperabilidad')
    for i, pair in enumerate(values, 8):
        for k, value in enumerate(pair):
            fields = measurement(i, bool(k), trials[i], case, False)
            state, merit, gap = struct.unpack('<BhH', fields)
            check(tuple(value) == (state & 3, False, merit, gap), f'Medida del lector en PH{i}')


def verify(output, *, short=False, damaged=False):
    """Auditar el orden, dos copias, cada byte F1 y los enlaces a su propia ronda."""
    tag = 'corta' if short else 'fallos de F1' if damaged else 'nominal'
    lines = output.splitlines()
    base = b'\n'.join(line for line in lines if not line.startswith(b'F1'))
    if not damaged:
        coast.verify(base, short)
    starts = [k for k, line in enumerate(lines) if line.startswith(b'RUN ')]
    check(len(starts) == 64, 'Numero de barridos incorrecto')
    counts = Counter()
    for pos in starts:
        mode, inv, case = map(int, lines[pos].split()[1:])
        trials = [coast.stimulus(i, mode, inv, case) for i in range(104)]
        end = next(n for n in range(pos+1, len(lines)) if lines[n].startswith(b'C1END '))
        c1 = lines[pos+1:end+1]
        packets = {}
        for line in c1[:-1]:
            raw = packet(line, b'C1 ', 72)
            packets[raw[0], raw[1]] = raw[:-4]
        groups = 0 if case == coast.PARTIAL else 16
        stop = end + 2*groups + 2
        f1 = lines[end+1:stop]
        parents = int(c1[-1].split(b'err=')[1])
        # Las rutas con ejecucion fallida vetan su fila y activan el indicador global.
        # El desborde de PH21 borra el CFI de A en angle_save pese a la asignacion.
        missing = sum(any(measurement(i, s, trials[i], case, False) == bytes(5)
                          for s in (False, True)) for i in range(8, 104))
        errors = parents + missing + bool(missing) + (case in (coast.OVER_OBS, coast.PARTIAL))
        errors += 2*groups if short else int(damaged and case in GOOD)
        check(f1[-1] == f'F1END count={groups} err={errors}'.encode(),
              f'Cierre F1 incorrecto {mode} {inv} {case} {tag} {f1[-1]!r}')
        check(lines[stop].startswith(b'Y1 '), 'Primer Y1 fuera de orden')
        for k, line in enumerate(f1[:-1]):
            turn, index = divmod(k, groups)
            raw = packet(line, b'F1 ', 72)
            parents_raw = b''.join(packets.get((3+128*turn, j), b'')
                                   for j in range(3*index, 3*index+3))
            expected = struct.pack('<BBBBI', 4+128*turn, index, mode, inv, zlib.crc32(parents_raw))
            check(raw[:8] == expected, f'Cabecera o CRC de enlace F1 distinto en {k}')
            lower = 8 + 6*index
            for i in range(lower, lower+6):
                for side in (False, True):
                    expected += measurement(i, side, trials[i], case, damaged)
            check(raw[:-4] == expected, f'Medida F1 distinta en {mode} {inv} {case} {tag} {k}')
            counts['paquetes'] += 1
        if case in GOOD and not short:
            y1 = lines[stop:stop+208]
            interop(mode, inv, case, trials, c1, f1, y1, damaged)
            counts['lector'] += 1
        counts['admitidos' if not errors else 'vetos'] += 1
        counts['pausas'] += len(f1)
    check(counts['paquetes'] == 1920 and counts['pausas'] == 1984 and
          counts['admitidos'] == (0 if short or damaged else 16), 'Cobertura F1 incompleta')
    print('PASS FOCAL', tag, dict(counts), sha256(output).hexdigest(), flush=True)
    return base


def fast_edges(tmp, bits, expected):
    """Repetir las esquinas bajo el modo rapido de MSVC, incluidas las entradas no finitas."""
    finder = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    vc = subprocess.check_output([str(finder), '-latest', '-products', '*', '-requires',
                                  'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
                                  '-find', f'VC/Auxiliary/Build/vcvars{bits}.bat'], text=True).strip()
    check(Path(vc).is_file(), f'Falta MSVC de {bits} bits')
    stop = 'if not "%errorlevel%"=="0" exit /b 1'
    commands = ['@echo off', f'call "{vc}" >NUL', stop, 'set CL=', 'set _CL_=',
                'cl /nologo /std:c11 /utf-8 /fp:fast /W3 /WX /I. /O2 '
                f'/DHOST_BITS={bits} edges.c /Fe:fast.exe',
                stop, r'.\fast.exe >fast.txt', stop]
    batch = tmp / 'fast.cmd'
    batch.write_text('\n'.join(commands) + '\n', encoding='ascii')
    subprocess.run([str(batch)], cwd=tmp, check=True)
    check((tmp / 'fast.txt').read_bytes() == expected, 'Diferencia en modo rapido')
    print('PASS FOCAL MSVC /fp:fast', bits, flush=True)


def main(root, asan):
    """Todas las compilaciones de PC usan directorios efimeros y esperan hasta finalizar."""
    frozen()
    with tempfile.TemporaryDirectory(prefix='focal-host-') as folder:
        tmp = Path(folder)
        app, dl, original = generate(root, tmp)
        grid_program(tmp, app, dl, original)
        transfer_program(root, tmp, app, dl)
        results = []
        for bits in (64, 32):
            print('MSVC', bits, 'ASan', asan, flush=True)
            edges, nominal, short, damage = twin.build_run(
                tmp, bits, asan, ('edges', 'transfer', 'short', 'damage'))
            print('\n'.join(edges.decode('ascii').splitlines()), flush=True)
            fast_edges(tmp, bits, edges)
            base = verify(nominal)
            verify(short, short=True)
            check(base == verify(damage, damaged=True), 'Un defecto F1 altero C1 o Y1')
            pattern = rb'((?:F1|C1|Y1)END count=[0-9]+ err=)[0-9]+'
            check(re.sub(pattern, rb'\1', nominal) == re.sub(pattern, rb'\1', short),
                  'Una escritura corta modifico los paquetes')
            results.append((edges, nominal, short, damage))
        check(results[0] == results[1], 'Salida distinta por ABI')
    frozen()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio de DUAL y src')
    parser.add_argument('--asan', action='store_true', help='Activar ASan en MSVC')
    args = parser.parse_args()
    main(args.root.resolve(), args.asan)
