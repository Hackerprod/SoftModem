# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba de PC para el prestamo BUOY con entradas sinteticas de FOCAL.

Se comparan los bytes completos de los emisores y sus cierres en dos ABI.
La adquisicion y la entrega de SI se simulan. No hay radio, puerto ni muestras.
"""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

from angle_firmware_test import check, section
import focal_firmware_test as focal
import make_buoy as build
from make_confirm import encoded, source
from make_gap import once
from make_solo import fragment
from truth_layout_test import body
from twin_firmware_test import build_run


HERE = Path(__file__).resolve().parent
PROGRAMS = ('edges', 'transfer', 'short', 'damage')
FROZEN = {
    'make_focal.py': '118cea25e6ef38f537a918503b6aaa8463b194ac5a85a5bca03358ee11025cd9',
    'focal_firmware_test.py': 'd3ed2b2cef1fcafa8c099005e6880447d100348694e24f2c731c507923baa585',
    'focal_test_grid.inc': '60d272c7708d793ce4f744afde6f8a7ec083a9caf52085fc5822493e6e4e0391',
    'focal_test_edges.inc': 'dfc06951d902ac50231752aa041250343d0cdb865bd78b7d0d7bf9c5e7be0ecc',
    'make_buoy.py': '16821ef881b16700ec09029dd00d9f51f016e2c29687b21b5239dac5df45600a',
    'buoy_memory_fw.inc': '7a7c7ef34d53aae602d844f0635bef33b275167cf6528e719d0ff554c159d2ad',
}
POOL_SHA256 = '5c7a109fa1a32e5565b3cfab9b6334ebc4a67e71b682790bbe8c56473ece87c5'


def frozen():
    """Fijar el banco ampliado de PILOTS y comprobar su cadena de dependencias."""
    for name, digest in FROZEN.items():
        source(HERE / name, digest)
    focal.frozen()


def negative(paths, headers):
    """Verificar rechazos sin escritura, incluidos alias de las dos cabeceras."""
    a, b, c, d = paths
    files = paths + headers
    count = 0

    def reject(args):
        nonlocal count
        before = [p.read_bytes() for p in files]
        try:
            build.stage(args)
        except ValueError:
            check(before == [p.read_bytes() for p in files], 'Escritura durante rechazo BUOY')
            count += 1
            return
        raise ValueError('Entrada incorrecta admitida por BUOY')

    for values in ([], paths[:-1], paths + [a], [b, a, c, d], [a, b, c, c],
                   [a, b, a, d], [a, b, c, b], [a, b, c, a.parent], [a, b, c, c / 'x']):
        reject(values)
    for i, file in enumerate(files):
        alias = a.parent / f'alias{i}'
        os.link(file, alias)
        reject([a, b, alias, d] if file == d else [a, b, c, alias])
    for file in [a, b] + headers:
        data = file.read_bytes()
        try:
            file.write_bytes(data + b' ')
            reject(paths)
        finally:
            file.write_bytes(data)
    for module, name in ((focal.build, 'FOCAL'), (build, 'BUOY')):
        for suffix in ('_SHA256', '_DL_SHA256'):
            with patch.object(module, name + suffix, '0' * 64):
                reject(paths)
    print('PASS BUOY rechazos sin escritura', count, flush=True)


def generate(root, tmp, reference, downlink):
    """Verificar en TEMP la identidad de la fuente PHY y acotar todo cambio en C."""
    paths = [tmp / name for name in ('dual.c', 'dual-dl.c', 'app_main.c', 'dl_rar.c')]
    src, dl, dst, phy = paths
    headers = [tmp / build.HEADER_DIR / name for name in build.HEADERS]
    (tmp / build.HEADER_DIR).mkdir(parents=True)
    for path in [src, dl] + headers:
        shutil.copyfile(root / path.relative_to(tmp), path)
    for options in ([], ['-O']):
        for path in (dst, phy):
            path.write_bytes(b'pendiente')
        subprocess.run([sys.executable, '-B', *options, HERE / 'make_buoy.py', *paths],
                       cwd=tmp, check=True)
        app = source(dst, build.BUOY_SHA256)
        check(dst.read_bytes() == encoded(app), 'Codificacion BUOY incorrecta')
        check(phy.read_bytes() == encoded(downlink), 'Cambio en dl_rar.c')
    memory = focal.exact(app, 'buoy_memory_fw.inc')
    old = focal.exact(reference, 'focal_memory_fw.inc')
    wire = focal.exact(reference, 'focal_wire_fw.inc')
    updated = once(reference, old, memory)
    updated = once(updated, wire, build.wire(wire))
    updated = once(updated, '    focal_clear();\n    struct coast_history history',
                   '    buoy_begin();\n    struct coast_history history')
    check(updated == app and 'focal_points' not in app, 'Cambios fuera del prestamo')
    for path in (dst, phy):
        print('BUOY', path.name, sha256(path.read_bytes()).hexdigest(), flush=True)
    negative(paths, headers)
    return app


def declarations(root, app):
    """Usar los tipos y el arreglo declarados por la propia aplicacion."""
    folder = root / build.HEADER_DIR
    pool = source(folder / 'match_pool.h', POOL_SHA256)
    anchors = source(folder / 'anchor.h', build.HEADERS['anchor.h'])
    header = section(pool, 'enum { phases =', 'struct group {')
    header += section(anchors, 'enum { ANCHOR_ROUNDS=', 'static uint64_t t_boundary(')
    return header + focal.exact(app, 'buoy_memory_fw.inc') + fragment('buoy_test_guard.inc')


def programs(root, ref, tmp, before, app, dl, original):
    """Reutilizar los dobles de FOCAL y copiar las funciones de BUOY completas."""
    focal.grid_program(ref, before, dl, original)
    focal.transfer_program(root, ref, before, dl)
    for path in ref.iterdir():
        if path.suffix == '.inc' or path.name in ('transfer.c', 'damage.c', 'short.c', 'edges.c'):
            shutil.copyfile(path, tmp / path.name)
    old = focal.exact(before, 'focal_memory_fw.inc')
    memory = declarations(root, app)
    path = tmp / 'edges.c'
    code = once(path.read_text(encoding='utf8'), old, memory)
    lifecycle = body(code, 'static void lifecycle_pc(')
    adapted = lifecycle.replace('        focal_clear();', '        focal_clear();\n        buoy_begin();')
    adapted = adapted.replace('focal_points[0][0]', 'buoy_slot(0, 0)')
    adapted = adapted.replace('memcmp(focal_points,', 'memcmp(&anchors,')
    code = once(code, lifecycle, adapted)
    code = once(code, 'int main(void)\n{', fragment('buoy_test_edges.inc') +
                '\nint main(void)\n{\n    buoy_edges_pc();')
    check('focal_points' not in code, 'Quedo una referencia antigua en las esquinas')
    path.write_text(code, encoding='utf8')

    path = tmp / 'coast_test_fixture.inc'
    fixture = once(path.read_text(encoding='utf8'), old, memory)
    fixture = once(fixture, '!focal_fault && filled(focal_points, sizeof focal_points, 0)',
                   'buoy_active && !focal_fault && filled(&anchors, BUOY_BYTES, 0)')
    path.write_text(fixture + '''
static void buoy_clock_end_pc(void)
{
    assert(buoy_active);
    focal_clear();
    assert(!buoy_active && filled(&anchors, BUOY_BYTES, 0));
}
''', encoding='utf8')
    path = tmp / 'inspect.inc'
    code = once(path.read_text(encoding='utf8'), body(before, 'static void read_cfi('),
                body(app, 'static void read_cfi('))
    wire = focal.exact(before, 'focal_wire_fw.inc')
    code = once(code, wire, build.wire(wire))
    check(app.count(build.wire(wire)) == 1, 'El emisor probado no coincide con el generado')
    path.write_text(code, encoding='utf8')

    path = tmp / 'coast_test_sweep.inc'
    sweep = path.read_text(encoding='utf8')
    sweep = once(sweep, 'assert(!focal_attempt.state && wipes[sizeof focal_points] == 1);',
                 'assert(buoy_active && !focal_attempt.state && wipes[960] == 1);')
    sweep = once(sweep, 'assert(wipes[sizeof focal_points] == 2 && !focal_fault);',
                 'assert(!buoy_active && wipes[960] == 2 && !focal_fault);')
    sweep = once(sweep, 'filled(focal_points, sizeof focal_points, 0)', 'filled(&anchors, 960, 0)')
    for t, side in ((0, 1), (1, 0), (2, 0)):
        sweep = once(sweep, f'focal_points[{t}][{side}]', f'buoy_slot({t}, {side})')
    check('focal_points' not in sweep, 'Quedo una referencia antigua en los barridos')
    path.write_text(sweep, encoding='utf8')
    # Los ensayos de reloj no emiten informes. Liberar la vista al final de cada uno.
    path = tmp / 'timing.inc'
    timing = once(path.read_text(encoding='utf8'), '        late_rows = NULL;',
                  '        buoy_clock_end_pc();\n        late_rows = NULL;')
    path.write_text('static void buoy_clock_end_pc(void);\n' + timing, encoding='utf8')
    extra_commands(tmp, app)


def extra_commands(tmp, app):
    """Adaptar el doble de consola para las rutas sin adquisicion ni F1."""
    path = tmp / 'transfer.c'
    marker = 'static const char *expected_line(void)\n{'
    code = once(path.read_text(encoding='utf8'), marker, 'static int buoy_expected_pc;\n' + marker + r'''
    if (buoy_expected_pc) {
        assert(reporting && ticks >= 0 && ticks < buoy_expected_pc);
        if (buoy_expected_pc == 3 && ticks == 0) return "C1END count=%u err=%u\n";
        if (ticks == 2) return "Y1END count=%d err=%u\n";
        return "F1END count=%u err=%u\n";
    }''')
    path.write_text(code, encoding='utf8')
    receive = body(app, 'static void receive(')
    final = section(receive, '    discard(anchors, sizeof(anchors));', '\n')
    (tmp / 'buoy_finish.inc').write_text(final + '\n', encoding='ascii')
    extra = '#define main transfer_pc_main\n#include "transfer.c"\n#undef main\n'
    (tmp / 'commands.c').write_text(extra + fragment('buoy_test_commands.inc'), encoding='ascii')


def verify_commands(output, reference, asan):
    """Comparar completos los paquetes repetidos y exigir solo cierres sin adquisicion."""
    lines = reference.splitlines()

    def records(case):
        start = lines.index(f'RUN 2 0 {case}'.encode()) + 1
        stop = next(k for k in range(start, len(lines)) if lines[k].startswith(b'Y1END '))
        return lines[start:stop+1]

    normal = records(focal.coast.NORMAL)
    partial = records(focal.coast.PARTIAL)
    absent = [b'C1END count=0 err=1', b'F1END count=0 err=2', b'Y1END count=0 err=0']
    veto = [b'F1END count=0 err=1', b'F1END count=0 err=2']
    expected = absent + normal * 2 + absent + partial + veto + normal
    expected.append(f'PASS BUOY ASan={int(asan)}'.encode())
    check(output.splitlines() == expected, 'Fuga o cierre distinto entre comandos BUOY')
    print('PASS BUOY tres barridos iguales, parcial, dos sin adquisicion y dos vetos sin prestamo',
          sha256(output).hexdigest(), flush=True)


def main(root, asan):
    """Generar y compilar solo bajo TEMP. Todas las compilaciones esperan hasta el final."""
    frozen()
    with tempfile.TemporaryDirectory(prefix='buoy-host-') as temp:
        ref, tmp = Path(temp) / 'reference', Path(temp) / 'candidate'
        ref.mkdir()
        tmp.mkdir()
        before, dl, original = focal.generate(root, ref)
        app = generate(root, tmp, before, dl)
        programs(root, ref, tmp, before, app, dl, original)
        outputs = []
        for bits in (64, 32):
            print('MSVC', bits, 'ASan', asan, flush=True)
            control = build_run(ref, bits, asan, PROGRAMS)
            actual = build_run(tmp, bits, asan, PROGRAMS + ('commands',))
            for name, left, right in zip(PROGRAMS, control, actual[:-1], strict=True):
                check(left == right, f'Salida binaria distinta en {name} con ABI de {bits} bits')
            edges, nominal, short, damage, commands = actual
            print('\n'.join(edges.decode('ascii').splitlines()), flush=True)
            focal.fast_edges(tmp, bits, edges)
            base = focal.verify(nominal)
            focal.verify(short, short=True)
            check(base == focal.verify(damage, damaged=True), 'Un fallo F1 cambio C1 o Y1')
            verify_commands(commands, nominal, asan)
            outputs.append(actual)
            print('PASS BUOY igualdad binaria FOCAL en los cuatro ejecutables', bits, flush=True)
        check(outputs[0] == outputs[1], 'Diferencia por ABI')
    frozen()
    print('PASS BUOY PC MSVC 64 y 32 bits', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio de DUAL y src')
    parser.add_argument('--asan', action='store_true', help='Validar accesos con ASan de MSVC')
    args = parser.parse_args()
    main(args.root.resolve(), args.asan)
