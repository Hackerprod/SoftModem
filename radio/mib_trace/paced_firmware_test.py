# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprobar PACED en una copia temporal del banco de PC de MIDPOINT.

Se prueban las llamadas de espera y el orden de los intentos. El banco
no usa puertos ni placa y no mide latencia, radio ni entrega fisica.
"""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

from angle_firmware_test import check, section
from make_confirm import encoded, source
from make_gap import once
import make_paced as build
import midpoint_firmware_test as midpoint
import twin_firmware_test as twin
from truth_layout_test import body


HERE = Path(__file__).resolve().parent
FROZEN = {
    'make_midpoint.py': '1b6f729a429dda2183dfd1524648a5635e4564ada281f58eb0ff32f15b2d0084',
    'midpoint_firmware_test.py': 'dff90402ccf893164f4187fa976625d520de103f5da40d14f086fd0537f4e0f0',
    'midpoint_test_timing.inc': '84926cd920235cca2bc9767857388bfaded9fa601b380100a573ed8220adffcf',
    'make_paced.py': '247bab7de57dba1c26b4cb4b5bb813cb0b64032f913c2e83ae9874534a53e183',
    'paced_test_wait.inc': '4b18d93fd7a5a6525b60019e4d4730e566a35b6dc67b686c35301b4a623ae42c',
}


def frozen():
    """Comprobar las fuentes compartidas antes y despues de ejecutar el banco."""
    midpoint.frozen()
    for name, digest in FROZEN.items():
        source(HERE / name, digest)


def negative(paths):
    """Exigir el rechazo previo a cualquier escritura de ruta, alias o huella invalida."""
    a, b, c, d = paths
    count = 0

    def reject(args):
        nonlocal count
        before = [p.read_bytes() for p in paths]
        try:
            build.stage(args)
        except ValueError:
            check(before == [p.read_bytes() for p in paths], 'Cambios tras rechazo de PACED')
            count += 1
            return
        raise ValueError('PACED acepto una entrada incorrecta')

    for case in ([], paths[:3], paths + [c], [b, a, c, d], [a, b, a, d], [a, b, c, b],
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
    for name in ('DUAL_SHA256', 'DUAL_DL_SHA256', 'MIDPOINT_SHA256', 'MIDPOINT_DL_SHA256',
                 'PACED_SHA256', 'PACED_DL_SHA256'):
        with patch.object(build, name, '0' * 64):
            reject(paths)
    for name in ('midpoint', 'downlink'):
        with patch.object(build.make_midpoint, name, return_value='alterado'):
            reject(paths)
    print('PASS PACED rechazos sin escritura', count, flush=True)


def reports(app):
    """Separar los dos informes contiguos sin tocar el resto de la aplicacion."""
    start = '/* Preservar las filas auditables aun en una sesion vetada.'
    return section(app, start, '/* Retain the existing aggregate')


def generate(root, tmp, base, dl):
    """Revertir las cuatro esperas y exigir una coincidencia total con MIDPOINT."""
    paths = [tmp / name for name in ('dual.c', 'dual-dl.c', 'app_main.c', 'dl_rar.c')]
    a, b, c, d = paths
    for path in (a, b):
        path.write_bytes((root / path.name).read_bytes())
    for options in ([], ['-O']):
        for path in (c, d):
            path.write_bytes(b'pendiente')
        subprocess.run([sys.executable, '-B', *options, HERE / 'make_paced.py', *paths],
                       cwd=tmp, check=True)
        app = source(c, build.PACED_SHA256)
        check(c.read_bytes() == encoded(app), 'Finales de linea distintos')
        check(d.read_bytes() == encoded(dl) == (root / 'midpoint/dl_rar.c').read_bytes(),
              'Cambio el decodificador')
        original = once(app, build.PAUSE + reports(app), reports(app))
        for name in ('static void twin_report(', 'static void span_report('):
            new = body(app, name)
            old = once(new, '\n    vTaskDelay(PACED_TICKS);', '')
            old = once(old, 'vTaskDelay(PACED_TICKS);', 'vTaskDelay(1);')
            original = once(original, new, old)
        check(original == base, 'Cambio ajeno a las esperas')
        for path in (c, d):
            staged = root / 'paced' / path.name
            if staged.is_file():
                check(path.read_bytes() == staged.read_bytes(), 'Difiere el preparado ' + path.name)
    for path in (c, d):
        print('PACED', path.name, sha256(path.read_bytes()).hexdigest(), flush=True)
    negative(paths)
    return app


def configuration(root):
    """Usar los valores auditados de consola y reloj en la copia del banco."""
    path = root / 'src/apps/cell_scan/build/config/sdkconfig.h'
    header = source(path, midpoint.HEADER_SHA256)
    names = ('ESP_CONSOLE_UART_DEFAULT', 'ESP_CONSOLE_UART', 'ESP_CONSOLE_UART_NUM',
             'ESP_CONSOLE_SECONDARY_NONE', 'LIBC_STDOUT_LINE_ENDING_CRLF',
             'ESP_CONSOLE_UART_BAUDRATE', 'FREERTOS_HZ')
    values = ''.join(section(header, '#define CONFIG_' + name + ' ', '\n') + '\n'
                     for name in names)
    return values + '#define configTICK_RATE_HZ CONFIG_FREERTOS_HZ\n'


def transfer_program(root, tmp, base, app, dl):
    """Conservar los dos informes de PACED literales y variar solo los dobles de salida."""
    midpoint.transfer_program(root, tmp, base, dl)
    path = tmp / 'application.inc'
    original = path.read_text(encoding='utf8')
    report = build.PAUSE + reports(app)
    check(app.count(report) == 1, 'El informe no procede de PACED')
    path.write_text(once(original, reports(base), report), encoding='utf8')
    path = tmp / 'transfer.c'
    program = path.read_text(encoding='utf8')
    old = section(program, '/* Reproducir el cierre corto', 'static uint32_t esp_rom_crc32_le(')
    waits = source(HERE / 'paced_test_wait.inc', FROZEN['paced_test_wait.inc'])
    program = once(program, old, configuration(root) + waits + '\n')
    program = once(program, '                reporting = 1;',
                   '                assert(!pending && !ticks);\n                reporting = 1;')
    program = once(program, 'assert(ticks == 2 * length + (fault == PARTIAL ? 0 : 96));',
                   '''assert(!pending && ticks == 2 * length + (fault == PARTIAL ? 0 : 96) + 2);
                assert(ticks == (fault == PARTIAL ? 208 : 306));''')
    path.write_text(program, encoding='utf8')
    (tmp / 'short.c').write_text('#define PACED_ALL_SHORT 1\n#include "transfer.c"\n',
                                 encoding='ascii')


def verify(transfer, short):
    """Exigir el flujo original y calcular los errores del segundo ensayo por separado."""
    midpoint.verify(transfer)
    check(sha256(transfer).hexdigest() == midpoint.TRANSFER_SHA256,
          'Salida diferente a la transferencia de MIDPOINT')
    written = closes = full = partial = 0
    count = 0
    for line, other in zip(transfer.splitlines(True), short.splitlines(True), strict=True):
        if line.startswith(b'RUN '):
            fault = int(line.split()[-1])
            if fault == twin.PARTIAL:
                partial += 1
            else:
                full += 1
        elif line.startswith((b'T1 ', b'Y1 ')):
            written += 1
            count += 1
        elif line.startswith((b'T1END ', b'Y1END ')):
            # La quinta T1 del caso de escritura corta ya figura en el total original.
            already = int(fault == twin.SHORT_WRITE and line.startswith(b'T1END '))
            before, errors = line.rsplit(b'=', 1)
            suffix = errors[len(errors.rstrip()):]
            line = before + b'=' + str(int(errors) + count - already).encode('ascii') + suffix
            closes += 1
            count = 0
        check(line == other, 'Diferencia imprevista tras inyectar escrituras cortas')
    check((full, partial, closes) == (40, 4, 88), 'Faltan barridos o cierres')
    calls = full * 306 + partial * 208
    print(f'PASS PACED por ensayo {full}x306 + {partial}x208 = {calls} pausas de 27 ticks '
          f'previas=0 sin paquete={calls - written - closes} cierres={closes} '
          f'escrituras cortas en el segundo ensayo={written + closes}', flush=True)


def main(root, asan):
    """Repetir el banco de PC bajo ambas ABI sin limite de tiempo."""
    frozen()
    with tempfile.TemporaryDirectory(prefix='paced-host-') as folder:
        tmp = Path(folder)
        reference = tmp / 'reference'
        reference.mkdir()
        base, dl = midpoint.generate(root, reference)
        check(encoded(base) == (root / 'midpoint/app_main.c').read_bytes(),
              'Referencia MIDPOINT inesperada')
        app = generate(root, tmp, base, dl)
        files = twin.codec.codec_sources(root)
        print('Fuentes turbo', twin.codec.CODEC_HASH, flush=True)
        twin.rate_program(tmp, dl, files)
        twin.turbo_program(root, tmp, app, dl, files)
        transfer_program(root, tmp, base, app, dl)
        outputs = []
        for bits in (64, 32):
            print('MSVC', bits, 'ASan', asan, flush=True)
            rate, turbo, transfer, short = twin.build_run(
                tmp, bits, asan, ('rate', 'turbo', 'transfer', 'short'))
            check(rate.startswith(b'PASS dematch') and turbo.splitlines()[-2:] == [
                b'PASS SOLOARENA PHY sintetico en PC', b'PASS limpieza SI salidas=48'],
                'Cierre incompleto')
            print(rate.decode('ascii').strip(), flush=True)
            print('\n'.join(turbo.decode('ascii').splitlines()), flush=True)
            verify(transfer, short)
            outputs.append((rate, turbo.replace(f'ABI {bits}'.encode(), b'ABI'), transfer, short))
        check(outputs[0] == outputs[1], 'La salida depende del ancho de puntero')
        frozen()
        print('PASS PACED PC transferencia SHA256', sha256(transfer).hexdigest(), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio de DUAL, TWIN, MIDPOINT, SOLO, SOLOARENA y src')
    parser.add_argument('--asan', action='store_true', help='Comprobar memoria con MSVC ASan')
    args = parser.parse_args()
    main(args.root.resolve(), args.asan)
