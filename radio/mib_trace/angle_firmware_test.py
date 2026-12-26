# SPDX-License-Identifier: AGPL-3.0-or-later
"""Banco de PC para la medida y el transporte de ANGLE, sin acceso al receptor.

Compila los fragmentos generados en C11 y el mismo banco sobre CONFIRMHOLD.
Se inyectan acumuladores sinteticos, indicadores de inspeccion y errores.
No ejecuta FFT, turbo ni radio. Los resultados no miden recepcion o cadencia.
"""
import argparse
import base64
from hashlib import sha256
import math
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch
import zlib

import make_angle as build

HERE = Path(__file__).resolve().parent
NORMAL, ERRORS, EMPTY, OVER_CAL, OVER_OBS, SHORT_PRINT, PARTIAL = range(7)


def check(ok, description):
    """Verificar tambien en el interprete optimizado."""
    if not ok:
        raise ValueError(description)


def section(text, first, last):
    """Extraer el fragmento exacto de un punto de entrada no ambiguo."""
    check(text.count(first) == 1, 'Ancla de prueba distinta ' + first)
    start = text.index(first)
    return text[start:text.index(last, start + len(first))]


def negative(paths, tmp):
    """Ensayar entradas y alias invalidos sin tocar los ficheros originales."""
    a, b, c, d = paths
    count = 0

    def reject(case):
        nonlocal count
        before = [p.read_bytes() for p in paths]
        try:
            build.stage(case)
        except ValueError:
            check(before == [p.read_bytes() for p in paths], 'Cambios tras rechazo')
            count += 1
            return
        raise ValueError('Generador acepto un caso negativo')

    for case in ([], paths[:-1], paths + [a], [b, a, c, d], [a, b, a, d], [a, b, c, b],
                 [a, b, c, c], [a, b, c, tmp], [a, b, c, tmp / 'missing' / 'target']):
        reject(case)
    for j, path in enumerate(paths):
        alias = tmp / f'alias{j}'
        os.link(path, alias)
        reject([a, b, c, alias] if j != 3 else [a, b, alias, d])
    for p in (a, b):
        old = p.read_bytes()
        p.write_bytes(old + b' ')
        reject(paths)
        p.write_bytes(old)
    for name in ('DUAL_SHA256', 'DUAL_DL_SHA256', 'CONFIRMHOLD_SHA256', 'DL_SHA256',
                 'ANGLE_SHA256', 'ANGLE_DL_SHA256'):
        with patch.object(build, name, '0' * 64):
            reject(paths)
    original = build.fragment
    for name in ('angle_types.inc', 'angle_phy.inc', 'angle_memory.inc', 'angle_wire.inc'):
        with patch.object(build, 'fragment', lambda f: original(f) + (' ' if f == name else '')):
            reject(paths)
    return count


def sources(root, tmp):
    """Regenerar en un temporal y comparar huellas e interfaces antes de compilar."""
    paths = [tmp / n for n in ('dual.c', 'dual-dl.c', 'app_main.c', 'dl_rar.c')]
    a, b, c, d = paths
    for path in (a, b):
        path.write_bytes((root / path.name).read_bytes())
    for options in ([], ['-O']):
        subprocess.run([sys.executable, '-B', *options, HERE / 'make_angle.py', *paths],
                       cwd=tmp, check=True)
        for p, digest in ((c, build.ANGLE_SHA256), (d, build.ANGLE_DL_SHA256)):
            data = p.read_bytes()
            check(sha256(data).hexdigest() == digest, 'Cambio de imagen ' + p.name)
            check(b'\n' not in data.replace(b'\r\n', b''), 'Finales de linea distintos')
            copy = root / 'angle' / p.name
            if copy.exists():
                check(copy.read_bytes() == data, 'Fuente de compilacion distinta ' + p.name)
    check(len({p.resolve() for p in paths}) == 4, 'Rutas solapadas')
    for p in (c, d):
        print(p.name, sha256(p.read_bytes()).hexdigest(), flush=True)
    print('Rechazos sin escritura', negative(paths, tmp), flush=True)
    base = root / 'confirmhold'
    old_app = build.source(base / c.name, build.CONFIRMHOLD_SHA256)
    old_dl = build.source(base / d.name, build.DL_SHA256)
    app, dl = c.read_text(encoding='utf8'), d.read_text(encoding='utf8')
    for name in ('angle_types.inc', 'angle_phy.inc', 'angle_memory.inc', 'angle_wire.inc'):
        part = build.fragment(name)
        check(app.count(part) == int(name != 'angle_phy.inc') and
              dl.count(part) == int(name in ('angle_types.inc', 'angle_phy.inc')),
              'Fragmento no compartido correctamente ' + name)
    # Aislar los unicos tres puntos de observacion sin regenerar sus llamadas.
    clean = build.once(dl, build.fragment('angle_types.inc') + '\n' +
                       build.fragment('angle_phy.inc') + '\n', '')
    hooks = ''
    for key, left, right, before in (
        ('01', 't01', 'later_b', '    if (filtered && !quality_coherence(&later_b, t01_b))'),
        ('23', 'prior', 'renewed', '        row->n8 = updates;'),
        ('11', 'a', 'b', '    row->t11a = ta;')
    ):
        end = clean.index(before)
        start = clean.rindex('\n', 0, clean.rindex('struct angle_row *observer =', 0, end)) + 1
        block = clean[start:end]
        clean = build.once(clean, block, '')
        extra = ', bool filtered' if key == '01' else ''
        hooks += (f'static void source{key}(struct quality_pair {left}, '
                  f'struct quality_pair {right}{extra})\n' + '{\n' + block + '}\n')
    check(clean == old_dl, 'Cambio PHY fuera de la observacion')
    # Deshacer solo los accesos al banco y las dos inserciones del informe.
    restore = build.once(app, build.fragment('angle_types.inc'),
                         'static struct quality_row *quality_rows;\n')
    restore = build.once(restore, build.fragment('angle_memory.inc') + '\n',
                         section(old_app, 'static struct anchor_sweep {', 'enum { QUALITY_BYTES'))
    read = ('        const struct angle_tracking f = angle_tracking_read(&quality_rows[k]);\n'
            '        const struct angle_tracking *q = &f;')
    check(restore.count(read) == 2, 'Lectores FOLLOW distintos')
    restore = restore.replace(read, '        const struct quality_row *q = &quality_rows[k];')
    restore = build.once(restore, '        angle_begin();',
                         '        quality_current = quality_rows ? &quality_rows[i] : NULL;')
    restore = build.once(restore, '            if (quality_rows) angle_finish(i, row->grant);\n',
                         section(old_app, '            if (quality_rows) {', '            row->crc ='))
    restore = build.once(restore, build.fragment('angle_wire.inc') + '\n', '')
    restore = build.once(restore, 'const struct quality_saved *q = &quality_rows[i];',
                         'const struct quality_row *q = &quality_rows[i];')
    restore = build.once(restore, '    angle_report();\n', '')
    check(restore == old_app, 'Cambio de la aplicacion fuera de la medida')
    return [(old_app, old_dl, ''), (app, dl, hooks)]


def fragments(tmp, app, dl, hooks):
    """Extraer ambas zonas de transferencia, observador, seguimiento y emisores."""
    program = section(app, 'static void discard(void *data', '/* SPDX-License-Identifier')
    program += section(app, 'enum { PHASE_BLOCK = 8,', '/* Alternate balanced blocks')
    program += section(app, 'static int late_arm(int i)', 'static void read_cfi(')
    program += section(app, '/* SPAN conserva los 80', '/* Retain the existing aggregate')
    physical = section(dl, 'struct quality_moments {', '/* Reuse the current symbol seven grid')
    if hooks:
        # Los dos modulos comparten los mismos tipos en una sola unidad de PC.
        physical = build.once(physical, build.fragment('angle_types.inc'), '')
    schedule = section(app, '        const bool post_cal = i >= ANCHOR_CAL;', '        uint32_t stamp=')
    inspect = section(app, '        uint32_t begin_work=sdr_cycles32();', '\n    }\n    join_reset();')
    for name, data in (('application', program), ('physical', physical + hooks),
                       ('schedule', schedule), ('inspect', inspect)):
        (tmp / (name + '.inc')).write_text(data, encoding='utf8')
    for source, target in (('angle_test_transfer.inc', 'test.c'),
                           ('angle_test_observer.inc', 'angle_test_observer.inc')):
        (tmp / target).write_bytes((HERE / source).read_bytes())


def compile_run(tmp, bits, observe, asan):
    """Compilar C11 con avisos como errores y sin limite de tiempo."""
    finder = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    bat = subprocess.check_output([str(finder), '-latest', '-products', '*', '-requires',
                                   'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
                                   '-find', f'VC/Auxiliary/Build/vcvars{bits}.bat'], text=True).strip()
    check(Path(bat).is_file(), f'No se encontro MSVC de {bits} bits')
    cmd = tmp / 'compile.cmd'
    flags = '/O1 /Z7 /fsanitize=address' if asan else '/O2'
    # Ejecutar bajo vcvars conserva las bibliotecas ASan de la ABI elegida.
    cmd.write_text('@echo off\ncall "' + bat + '" >NUL\nif errorlevel 1 exit /b 1\n'
                   'set CL=\nset _CL_=\ncl /nologo /std:c11 /utf-8 /W3 /WX '
                   f'{flags} /DHOST_BITS={bits} /DOBSERVE={observe} test.c /Fe:test.exe\n'
                   'if errorlevel 1 exit /b 1\n.\\test.exe >output.bin\nexit /b %errorlevel%\n',
                   encoding='ascii')
    subprocess.run([str(cmd)], cwd=tmp, check=True)
    return (tmp / 'output.bin').read_bytes()


def packet(line, prefix, size):
    """Verificar longitud, representacion canonica y CRC32 sin usar el lector del host."""
    check(line.startswith(prefix), 'Prefijo distinto')
    data = base64.b64decode(line[len(prefix):], validate=True)
    check(len(data) == size and base64.b64encode(data) == line[len(prefix):], 'Base64 distinto')
    check(zlib.crc32(data[:-4]) == int.from_bytes(data[-4:], 'little'), 'CRC incorrecto')
    return data


def expected(i, mode, case):
    """Derivar cada proyeccion directamente de los dos vectores de prueba."""
    if case == ERRORS and 8 <= i <= 15:
        return 2, [0] * 12
    if case == EMPTY or (case != ERRORS and i % 11 <= 1):
        return 0, [0] * 12
    choices = ((3, 4), (-3, 4), (-3, -4), (3, -4), (0, 5), (0, -5), (5, 0), (-5, 0),
               (8, 15), (-8, 15), (-8, -15), (8, -15))
    values = []
    for j in range(6):
        p, q = choices[(i + mode + 3*j) % 12]
        if j and not (i + j) % 17:
            p = q = 0
        norm = math.hypot(p, q, j + 1)
        values.extend(int(math.copysign(math.floor(abs(v)*10000/norm + 0.5), v)) for v in (p, q))
    return 1, values


def host_interop(mode, case, lines, end, packets):
    """Cruzar el emisor C y los lectores reales despues del calculo independiente."""
    import angle_wire
    import span_wire

    y = span_wire.Sweep(104)
    row = dict(mode=mode, angle=dict(count=None, err=None, packets=[]), transport=y.transport)
    for line in lines:
        angle_wire.consume(row, line)
    angle_wire.consume(row, end)
    for packet_text in packets:
        y.add(packet_text)
    row.update(y.finish(104, 0))
    if case in (ERRORS, SHORT_PRINT):
        try:
            angle_wire.admitted(row)
        except ValueError:
            pass
        else:
            raise ValueError('El lector acepto un cierre de error')
        if case == ERRORS:
            row['angle']['err'] = 0
            try:
                angle_wire.admitted(row)
            except ValueError:
                return
            raise ValueError('El lector acepto estados de error con cierre alterado')
        return
    values = angle_wire.admitted(row)
    check(len(values) == 96, 'Cantidad de posiciones distinta en el lector')
    for i, value in enumerate(values, 8):
        status, pq = expected(i, mode, case)
        target = tuple(zip(pq[::2], pq[1::2], strict=True)) if status else None
        check(value == target, f'Desacuerdo con el lector en PH{i}')


def verify(original, observed):
    """Exigir Y1 identico y vincular las dos rondas AG1 con los cuatro cuerpos Y1."""
    ref = iter(original.splitlines())
    result = iter(observed.splitlines())
    ag_count = y_count = 0
    for mode in (2, 3):
        for case in range(7):
            check(next(result) == next(ref) == f'RUN {mode} {case}'.encode(), 'Serie distinta')
            blocked = case in (OVER_CAL, OVER_OBS, PARTIAL)
            errors = 8 if case == ERRORS else int(blocked or case == SHORT_PRINT)
            lines = [next(result) for _ in range(0 if blocked else 96)]
            ag = [packet(line, b'AG1 ', 60) for line in lines]
            ag_count += len(ag)
            end = next(result)
            check(end == f'AG1END count={len(ag)//2} err={errors}'.encode(),
                  f'Cierre AG1 distinto {mode} {case}')
            bodies = {}
            packets = []
            size = 103 if case == PARTIAL else 104
            skip = {OVER_CAL: 4, OVER_OBS: 21}.get(case)
            for turn, version in enumerate((3, 131)):
                for i in range(size):
                    if i == skip:
                        continue
                    line = next(result)
                    check(next(ref) == line, f'Y1 distinto de CONFIRMHOLD {mode} {case} {turn} {i}')
                    y = packet(line, b'Y1 ', 105)
                    packets.append(line[3:])
                    check(y[0] == version and int.from_bytes(y[1:3], 'little') == i, 'Orden Y1')
                    bodies[turn, i] = y[:101]
                    y_count += 1
            check(next(result) == next(ref) ==
                  f'Y1END count={size} err={2 if skip is not None else 0}'.encode(), 'Cierre Y1')
            for index, raw in enumerate(ag):
                version, pair, actual_mode, state, link, *components = struct.unpack('<BBBBI24hI', raw)
                first = 8 + 2 * pair
                check(pair == index % 48 and actual_mode == mode and version == (1, 129)[index//48],
                      'Cabecera AG1')
                if index >= 48:
                    check(raw[1:-4] == ag[pair][1:-4], 'Copias AG1 distintas')
                chain = b''.join(bodies[r, j] for r in (0, 1) for j in (first, first+1))
                check(zlib.crc32(chain) == link, 'Enlace de cuerpos Y1 incorrecto')
                sa, a = expected(first, mode, case)
                sb, b = expected(first+1, mode, case)
                check(state == sa + 4 * sb and components[:-1] == a+b,
                      f'Estado o componentes en {mode} {case} {pair}')
            if not blocked:
                host_interop(mode, case, lines, end, packets)
    check(next(ref, None) is None and next(result, None) is None, 'Salida adicional')
    print(f'PASS 14 barridos sinteticos por imagen, {y_count} Y1 identicos, {ag_count} AG1, '
          'lector 4 admitidos y 6 rechazos esperados',
          flush=True)


def main(root, asan=False):
    """No escribir en staging ni utilizar el puerto o resultados de campo."""
    with tempfile.TemporaryDirectory(prefix='angle-c11-') as folder:
        tmp = Path(folder)
        images = sources(root, tmp)
        digests = []
        for bits in (32, 64):
            print('MSVC', bits, 'AddressSanitizer', asan, flush=True)
            outputs = []
            for observe, data in enumerate(images):
                fragments(tmp, *data)
                outputs.append(compile_run(tmp, bits, observe, asan))
            verify(*outputs)
            digests.append([sha256(out).hexdigest() for out in outputs])
        check(digests[0] == digests[1], 'Cambio de salida con el ancho de puntero')
        print('PASS salida comun CONFIRMHOLD y ANGLE', *digests[0], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio de DUAL y CONFIRMHOLD')
    parser.add_argument('--asan', action='store_true', help='Comprobar memoria con MSVC ASan')
    args = parser.parse_args()
    main(args.root.resolve(), args.asan)
