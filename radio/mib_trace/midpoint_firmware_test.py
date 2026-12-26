# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba MIDPOINT en PC con el banco de TWIN y un reloj sintetico.

No usa puertos ni registros fisicos. Las marcas, los prefijos y las respuestas
de SI del banco de transferencia son dobles. El turbo se prueba por separado.
"""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from unittest.mock import patch

from angle_firmware_test import check, packet, section
from make_confirm import encoded, source
from make_gap import once
import make_midpoint as build
import twin_firmware_test as twin
from truth_layout_test import body


HERE = Path(__file__).resolve().parent
FROZEN = {
    'make_twin.py': '7ee392e24a73b076bfd0858ba9c674bcd77143acef2c16a1b6277f5752596893',
    'twin_firmware_test.py': '635afb74549b06bd6d7e2c6cbdb8ea95962db2763c7071f4babab9f35c05cb7a',
    'twin_test_transfer.inc': '3a5d742b1a14443c699f16fef1feb5b8002ea09bd4532d7e4bcdd2325eeec241',
    'twin_test_rate.inc': 'c036a7e81c55b46ec1ad703f72c409fcde9cc82ba4a8d5181595ecbd110e5f35',
    'twin_test_release.inc': '74073dbb24ce4b12c35683533bfd67e13e0cf8fbed6611ab96abbce1a6b76692',
    'soloarena_phy_test.py': 'da2a2cdf62bfe75f7d489e95898ce7de3f4b020a6eaedeb054609b9017431b18',
    'soloarena_test_phy.inc': '818a739b3f78985f9c365de538e71b4bf2bd3557cbe5c7525de6ed423e6a2524',
}
RX_SHA256 = '10a4ba2ec3272b8f4e82f50844ac89bbc2801ec300ce768eed2495927bc0535d'
SDR_SHA256 = '0e2c8dea1332eef9aa3ee0290fdbfae4a5edad7ae8e55ce3debf40d5adf7d37a'
CONFIG_SHA256 = 'a4838db452c00d526441c80be6c5623ffd62415aa9f77137983b83f2b9e1a9f8'
HEADER_SHA256 = '2f293fbca4e8e6d628d8ac6d6980b8f1a5cdc76922a4e2df4adc593160b9dd8a'
TRANSFER_SHA256 = 'cbcad80a06a98ba0e5f10a2d65ae8dbd3c8f8ca4cf7c8ffddb3583e590b7e3ec'


def frozen():
    """Controlar los programas compartidos antes y despues de usar la copia temporal."""
    for name, digest in FROZEN.items():
        source(HERE / name, digest)


def negative(paths):
    """Rechazar entradas, alias y huellas incorrectas sin escribir ningun destino."""
    a, b, c, d = paths
    count = 0

    def reject(case):
        nonlocal count
        before = [path.read_bytes() for path in paths]
        try:
            build.stage(case)
        except ValueError:
            check(before == [path.read_bytes() for path in paths], 'Cambios tras rechazo')
            count += 1
            return
        raise ValueError('MIDPOINT acepto una entrada incorrecta')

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
    for name in ('DUAL_SHA256', 'DUAL_DL_SHA256', 'TWIN_SHA256', 'TWIN_DL_SHA256',
                 'MIDPOINT_SHA256', 'MIDPOINT_DL_SHA256'):
        with patch.object(build, name, '0' * 64):
            reject(paths)
    for name in ('twin', 'downlink'):
        with patch.object(build.make_twin, name, return_value='alterado'):
            reject(paths)
    print('PASS MIDPOINT rechazos sin escritura', count, flush=True)


def generate(root, tmp):
    """Fijar las dos salidas en ambos modos de Python y aislar la unica diferencia."""
    paths = [tmp / name for name in ('dual.c', 'dual-dl.c', 'app_main.c', 'dl_rar.c')]
    a, b, c, d = paths
    for path in (a, b):
        path.write_bytes((root / path.name).read_bytes())
    base = source(root / 'twin' / c.name, build.TWIN_SHA256)
    phy = source(root / 'twin' / d.name, build.TWIN_DL_SHA256)
    trigger = '        if (!capture(s, at - 20 * us, false, &b, &t)) continue;'
    check(trigger in body(base, 'static void read_cfi('), 'Cambio el disparo de TWIN')
    prefix, suffix = base.split(trigger)
    for options in ([], ['-O']):
        for path in (c, d):
            path.write_bytes(b'pendiente')
        subprocess.run([sys.executable, '-B', *options, HERE / 'make_midpoint.py', *paths],
                       cwd=tmp, check=True)
        app = source(c, build.MIDPOINT_SHA256)
        check(c.read_bytes() == encoded(app), 'Finales de linea incorrectos')
        check(app.startswith(prefix) and app.endswith(suffix), 'Cambio otra parte de la aplicacion')
        check(d.read_bytes() == encoded(phy) == (root / 'twin' / d.name).read_bytes(),
              'Cambio el decodificador')
        for path in (c, d):
            staged = root / 'midpoint' / path.name
            if staged.is_file():
                check(path.read_bytes() == staged.read_bytes(), 'Difiere el preparado ' + path.name)
    for path in (c, d):
        print(path.name, sha256(path.read_bytes()).hexdigest(), flush=True)
    negative(paths)
    return app, phy


def receiver(root, app):
    """Tomar solo las constantes y la conversion a Hz de las fuentes auditadas."""
    component = root / 'src/components/esp_sdr'
    scan = root / 'src/apps/cell_scan'
    config = source(scan / 'sdkconfig', CONFIG_SHA256)
    sdk = source(scan / 'build/config/sdkconfig.h', HEADER_SHA256)
    sdr = source(component / 'include/esp_sdr/esp_sdr.h', SDR_SHA256)
    rx = source(component / 'src/esp_sdr_rx.c', RX_SHA256)
    check('CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ=240' in config.splitlines(), 'Frecuencia no prevista')
    check('probe ? ESP_SDR_RATE_40MSPS : ESP_SDR_RATE_16MSPS' in body(app, 'static bool capture('),
          'Otra frecuencia de captura')
    code = section(sdk, '#define CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ ', '\n') + '\n'
    code += section(sdr, '#define ESP_SDR_SAMPLES_MAX ', '\n') + '\n'
    code += section(sdr, 'enum esp_sdr_rate {', '};') + '};\n'
    code += body(rx, 'uint32_t esp_sdr_rx_rate_hz(')
    code += section(app, 'enum { burst_n = ', '};') + '};\n'
    code += section(app, 'enum { cp_span = ', '};') + '};\n'
    print('PASS configuracion y controlador RX', RX_SHA256, flush=True)
    return code


def transfer_program(root, tmp, app, dl):
    """Adaptar solo los dobles temporales y conservar intacta la funcion probada."""
    twin.transfer_program(tmp, app, dl)
    path = tmp / 'transfer.c'
    program = path.read_text(encoding='utf8')
    constants = section(program, 'enum { us = 240,', 'struct sib1_info {')
    program = once(program, constants, receiver(root, app) + 'enum { ESP_SDR_RAR_CRC_BYTES = 3 };\n')
    marker = 'static struct phase_row rows[PHASE_CAPACITY];'
    instrument = (HERE / 'midpoint_test_timing.inc').read_text(encoding='ascii')
    program = once(program, marker, marker + '\n' + instrument)
    program = once(program, '    *t = at;\n    now = at + ms;',
                   '    *t = midpoint_stamp(at);\n    now = *t + ms;')
    program = once(program, '    *locked = true;\n    return nominal;',
                   '    return midpoint_refine(nominal, locked);')
    program = once(program, 'read_cfi(&s, now, join_inverse ? 955 : 0, 0, frame_cycles);',
                   'midpoint_read(&s, mode, join_inverse, -1, 0);')
    marker = '    puts("PASS transferencia TWIN");'
    program = once(program, marker, marker + '\n    midpoint_clocks();')
    path.write_text(program, encoding='utf8')
    inspect = (tmp / 'inspect.inc').read_text(encoding='utf8')
    check(body(inspect, 'static void read_cfi(') == body(app, 'static void read_cfi('),
          'El banco altero la funcion medida')


def verify(transfer):
    """Comprobar el calendario absoluto y las dos copias de cada marca en el transporte."""
    parts = transfer.splitlines(keepends=True)
    status = parts.pop().strip()
    check(status == b'PASS MIDPOINT adelanto=2850 transferencia=4576 reloj=2912 nominales=7487 offsets=2853',
          'Cobertura incompleta del reloj')
    twin.verify(b''.join(parts))
    offset = None
    marks = 0
    for line in parts:
        if line.startswith(b'RUN '):
            fault = int(line.split()[-1])
            offset = 2850 - (0 if not fault else 88 + 4 * (fault - 1))
        elif line.startswith(b'Y1 '):
            raw = packet(line.strip(), b'Y1 ', 105)
            check(struct.unpack_from('<qh', raw, 10) == (offset, 0) and raw[3] & 8,
                  'Marca, correccion o deteccion incorrecta')
            marks += 1
    check(marks == 9128, 'Numero de marcas Y1 inesperado')
    print(status.decode('ascii'), 'Y1 comprobados', marks, flush=True)


def main(root, asan):
    """Compilar en TEMP sin limite de tiempo y cotejar las dos ABI de PC."""
    frozen()
    with tempfile.TemporaryDirectory(prefix='midpoint-host-') as folder:
        tmp = Path(folder)
        app, dl = generate(root, tmp)
        files = twin.codec.codec_sources(root)
        print('Fuentes turbo', twin.codec.CODEC_HASH, flush=True)
        twin.rate_program(tmp, dl, files)
        twin.turbo_program(root, tmp, app, dl, files)
        transfer_program(root, tmp, app, dl)
        outputs = []
        for bits in (64, 32):
            print('MSVC', bits, 'ASan', asan, flush=True)
            rate, turbo, transfer = twin.build_run(tmp, bits, asan, ('rate', 'turbo', 'transfer'))
            check(rate.startswith(b'PASS dematch') and turbo.splitlines()[-2:] == [
                b'PASS SOLOARENA PHY sintetico en PC', b'PASS limpieza SI salidas=48'],
                'Cierre incompleto')
            print(rate.decode('ascii').strip(), flush=True)
            print('\n'.join(turbo.decode('ascii').splitlines()), flush=True)
            verify(transfer)
            outputs.append((rate, turbo.replace(f'ABI {bits}'.encode(), b'ABI'), transfer))
        check(outputs[0] == outputs[1], 'La salida depende del ancho de puntero')
        frozen()
        digest = sha256(transfer).hexdigest()
        check(digest == TRANSFER_SHA256, 'Salida diferente a la del banco sin ASan')
        print('PASS MIDPOINT PC transferencia SHA256', digest, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio de DUAL, TWIN, SOLO, SOLOARENA y src')
    parser.add_argument('--asan', action='store_true', help='Comprobar memoria con MSVC ASan')
    args = parser.parse_args()
    main(args.root.resolve(), args.asan)
