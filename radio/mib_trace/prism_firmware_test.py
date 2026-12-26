# SPDX-License-Identifier: AGPL-3.0-or-later
"""Banco de PC para las medidas C/D y la memoria prestada de PRISM."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import tempfile

import make_prism as build
from make_confirm import source
from truth_layout_test import body

HERE = Path(__file__).resolve().parent


def check(condition, message):
    """Abortar el banco al primer desacuerdo verificable."""
    if not condition:
        raise ValueError(message)


def c_source():
    """Ensamblar los includes reales con un shim complejo portable para MSVC."""
    header = r'''#include <assert.h>
#include <float.h>
#include <limits.h>
#include <math.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <xmmintrin.h>
enum { ANCHOR_CAL = 8, PHASE_CAPACITY = 104, TWIN_SLOTS = 96,
       ANCHOR_CAPACITY = 72, NCRS = 100 };
struct test_twin_state { uint8_t reserved[8]; };
static struct test_twin_state test_twin;
static struct test_twin_state *twin_data(void) { return &test_twin; }
static void *g_x0;
static int capture_behavior, capture_calls;
typedef struct { float re, im; } cplxf;
#define crealf(x) ((x).re)
#define cimagf(x) ((x).im)
struct anchor_t { uint32_t align; unsigned char bytes[12]; };
_Alignas(uint32_t) struct anchor_t anchors[ANCHOR_CAPACITY];
enum { burst_n = 16380 };
static int phase_count, si_used_cfi = 1, anchor_run = 1, twin_active = 1;
static void discard(void *value, size_t length)
{
    memset(value, 0, length);
}
static int esp_sdr_si_from_capture(const uint32_t *words, int n, int start, int sf,
                                   uint8_t *payload, size_t capacity);
'''
    return (header + '#include "prism_types_fw.inc"\n'
            + 'struct focal_observer focal_attempt;\n'
            + '''static int esp_sdr_si_from_capture(const uint32_t *words, int n, int start, int sf,
                                   uint8_t *payload, size_t capacity)
{
    ++capture_calls;
    assert(words && n == burst_n && start >= 0 && sf == 5 && payload && capacity == 2);
    payload[0] = 0x5a; payload[1] = 0xa5;
    if (focal_attempt.state == FOCAL_ARMED) {
        focal_attempt.state = FOCAL_DONE;
        focal_attempt.value[0] = FOCAL_VALID | (capture_behavior == 1 ? 2 : 1);
        focal_attempt.value[1] = focal_attempt.value[2] = 0;
        focal_attempt.value[3] = focal_attempt.value[4] = 0;
        focal_attempt.c_code = 126;
        focal_attempt.d_code = 63;
        focal_attempt.metrics_ready = capture_behavior != 2;
    }
    if (capture_behavior == 3) return -1;
    if (capture_behavior == 4) return 3;
    return 2;
}
'''
            + '#include "prism_memory_fw.inc"\n'
            + '#include "prism_phy_fw.inc"\n'
            + '#include "prism_test_metrics.inc"\n'
            + '#include "prism_test_edges.inc"\n'
            + '''int main(void)
{
    prism_metrics_pc();
    prism_memory_pc();
    prism_capture_pc();
    puts("PASS PRISM PC sintetico");
    return 0;
}
''')


def compiler(bits):
    """Localizar la instalacion MSVC del ABI solicitado."""
    program_files = os.environ.get('ProgramFiles(x86)')
    check(program_files is not None, 'No esta definido ProgramFiles(x86)')
    finder = Path(program_files) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    vc = subprocess.check_output([
        str(finder), '-latest', '-products', '*', '-requires',
        'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
        '-find', f'VC/Auxiliary/Build/vcvars{bits}.bat'], text=True).strip()
    check(Path(vc).is_file(), f'Falta MSVC de {bits} bits')
    return vc


def run_one(tmp, bits, asan, fast):
    """Compilar y ejecutar la misma prueba con las opciones pedidas."""
    vc = compiler(bits)
    name = f'prism_{bits}_' + ('asan' if asan else 'normal') + ('_fast' if fast else '')
    flags = '/O1 /Z7 /fsanitize=address' if asan else '/O2'
    if fast:
        flags += ' /fp:fast'
    stop = 'if not "%errorlevel%"=="0" exit /b 1'
    commands = ['@echo off', f'call "{vc}" >NUL', stop,
                'set CL=', 'set _CL_=',
                f'cl /nologo /std:c11 /utf-8 /W3 /WX /I. {flags} '
                f'/DHOST_BITS={bits} prism_test.c /Fe:{name}.exe', stop,
                f'.\\{name}.exe >{name}.txt', stop]
    batch = tmp / f'{name}.cmd'
    batch.write_text('\n'.join(commands) + '\n', encoding='ascii')
    subprocess.run([str(batch)], cwd=tmp, check=True)
    output = (tmp / f'{name}.txt').read_bytes()
    expected = b'PASS PRISM metricas C/D, complejos, cero, no finitos y limites\r\n'
    expected += b'PASS PRISM reserva=1152, 192 medidas, bordes y cierre\r\n'
    expected += b'PASS PRISM captura, error de calibracion, rechazo y cierre\r\n'
    expected += b'PASS PRISM PC sintetico\r\n'
    check(output == expected, f'Salida inesperada MSVC {bits} ASan={asan} fast={fast}: {output!r}')
    print(f'PASS PRISM MSVC={bits} ASan={int(asan)} fast={int(fast)} '
          f'SHA256={sha256(output).hexdigest()}', flush=True)
    return output


def generated(root, tmp):
    """Generar app y downlink en TEMP y revisar los diagnosticos PH acotados."""
    folder = tmp / 'generated'
    folder.mkdir()
    app_path, dl_path = folder / 'app_main.c', folder / 'dl_rar.c'
    build.stage([root / 'dual.c', root / 'dual-dl.c', app_path, dl_path])
    app = source(app_path, build.PRISM_SHA256)
    downlink = source(dl_path, build.PRISM_DL_SHA256)
    check(app.count('prism_capture(') == 3, 'Las dos rutas no prestan PRISM')
    read = body(app, 'static void read_cfi(')
    check(read.lstrip().startswith('static void read_cfi') and
          read.index('prism_begin();') < read.index('struct coast_history history = {0};') and
          'if (s->regs) read_cfi(' in app,
          'El prestamo se abre fuera del flujo despues de la seleccion')
    check(app.count('static bool prism_pair_valid(') == 1 and
          app.count('static void prism_report(') == 1, 'Falta el cierre F1 real')
    check('packet[64] = data->reserved[pair - 16];' in app,
          'No se transmite diagnostico en C1')
    check('pair >= 16 && pair < 16 + ANCHOR_CAL' in app,
          'El diagnostico no esta limitado a PH0..7')
    valid = body(app, 'static bool coast_valid(')
    precheck = body(app, 'static bool coast_source(')
    for code in range(1, 7):
        check(f'prism_diag_set(i, {code});' in precheck,
              f'Falta diagnostico de calibracion {code}')
    check('prism_diag_set(i, 7);' in app, 'Falta diagnostico de calibracion 7')
    diag = body(app, 'static void prism_diag_set(')
    check('if ((unsigned)i < ANCHOR_CAL' in diag and
          '!twin_data()->reserved[i]' in diag and
          'prism_diag_set(i, PRISM_DIAG_CLOSE);' in app and
          'twin_data()->calibration[i] = TWIN_FAULT;' in app,
          'La clase de cierre no identifica la fila PH que falla')
    close_pattern = (r'if \(!coast_valid\(i, &history\)\).*?'
                     r'if \(i < ANCHOR_CAL\).*?'
                     r'prism_diag_set\(i, PRISM_DIAG_CLOSE\);.*?'
                     r'calibration\[i\] = TWIN_FAULT;')
    check(re.search(close_pattern, app, re.DOTALL) is not None and
          'if (errors && !has_cal_class)' not in app and
          'twin_data()->reserved[0] = PRISM_DIAG_CLOSE' not in app,
          'Un error global se atribuye incorrectamente a PH0')
    check('prism_diag_set(i, 8)' not in app and 'reserved[i] = 8;' not in app,
          'La clase 8 reservada se esta emitiendo')
    check(downlink.count('static bool prism_metrics(') == 1 and
          'prism_metrics(soft, ks, hp0, hp1, g_h2, g_h3' in downlink,
          'El downlink generado no ejecuta las metricas de cuatro puertos')
    return app, downlink


def main(root, asan):
    """Ejecutar en TEMP pruebas numericas y de limites sin usar interfaz de radio."""
    root = root.resolve()
    check(root.is_dir() and (root / 'dual.c').is_file() and (root / 'dual-dl.c').is_file(),
          'El directorio de entrada debe contener dual.c y dual-dl.c')
    with tempfile.TemporaryDirectory(prefix='prism-host-', ignore_cleanup_errors=True) as folder:
        tmp = Path(folder)
        app, downlink = generated(root, tmp)
        print('PASS PRISM imagen generada', sha256(app.encode()).hexdigest(),
              sha256(downlink.encode()).hexdigest(), flush=True)
        for name in ('prism_types_fw.inc', 'prism_memory_fw.inc', 'prism_phy_fw.inc',
                     'prism_test_metrics.inc', 'prism_test_edges.inc'):
            path = HERE / name
            check(path.is_file(), f'Falta el include PRISM {name}')
            (tmp / name).write_bytes(path.read_bytes())
        (tmp / 'prism_test.c').write_text(c_source(), encoding='ascii')
        results = []
        for bits in (64, 32):
            results.append(run_one(tmp, bits, asan, False))
            results.append(run_one(tmp, bits, asan, True))
        check(all(value == results[0] for value in results), 'Salida distinta entre ABI u opciones')
    print(f'PASS PRISM PC completo ASan={int(asan)}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio con dual.c y dual-dl.c')
    parser.add_argument('--asan', action='store_true', help='Usar AddressSanitizer MSVC')
    args = parser.parse_args()
    main(args.root, args.asan)
