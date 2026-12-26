# SPDX-License-Identifier: AGPL-3.0-or-later
"""Verificar SEVEN generado y su instrumento con entradas sinteticas aisladas."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

import make_seven
import prism_firmware_test as prism_test


HERE = Path(__file__).resolve().parent


def check(condition, message):
    """Detener la prueba ante cualquier contrato incompleto."""
    if not condition:
        raise ValueError(message)


def function(text, signature):
    """Extraer una funcion C balanceando llaves."""
    start = text.index(signature)
    opening = text.index('{', start)
    depth, end = 1, opening + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end] + '\n'


def generated(root, temporary):
    """Staging temporal y comprobacion del orden de los hooks generados."""
    folder = temporary / 'generated'
    folder.mkdir()
    app_path, dl_path = folder / 'app_main.c', folder / 'dl_rar.c'
    make_seven.stage([root / 'dual.c', root / 'dual-dl.c', app_path, dl_path])
    app = app_path.read_text(encoding='utf-8')
    dl = dl_path.read_text(encoding='utf-8')
    check(app.count('seven_open(treated);') == 1 and
          app.count('seven_close(&trial->witness, assigned)') == 1,
          'El app no abre y cierra exactamente un testigo por ciclo')
    check(dl.count('struct seven_witness {') == 1 and
          dl.index('struct seven_witness {') < dl.index('bool seven_close('),
          'El tipo seven_witness no precede su definicion')
    check(dl.count('static struct seven_state seven_state;') == 1 and
          dl.count('seven_hash_float(bits[bi]);') == 1,
          'Falta estado local o huella unica de componentes')
    quality = dl.index('if (filtered && !seven_mix_s7(filtered, q, grid, ref, k))')
    angle = dl.index('q->angle = (int)lroundf(1000.0f * angle);')
    refresh = dl.index('epoch_refresh(work, table, quality, late, grid, l)')
    update = dl.index('seven_refresh_x(table, quality)')
    gain = dl.index('gain_epoch(&gs, gain, table, quality, l, pair, kidx_in)', update)
    check(angle < quality and refresh < update < gain,
          'El orden de medida s7, refresco s8 y ganancia no coincide')
    check('if (seven_state.active && subframe == 5 && (!late || !counts || !gain))' in dl,
          'No se rechaza la ejecucion fuera de la ventana PRISM completa')
    check('if (seven_state.active && subframe == 5 && l <= 7)' in dl,
          'La huella no se limita a las componentes hasta s7')
    check('#include "seven_phy_fw.inc"' not in dl and
          '#include "seven_phy_types.inc"' not in dl,
          'Los includes SEVEN deben quedar embebidos en la salida')
    return app, dl


def c_source(dl):
    """Construir el banco C++ con los helpers reales de smooth/SEVEN."""
    prefix = r'''#include <cassert>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
typedef std::complex<float> cplxf;
static int PCI;
enum { NCRS = 100, MAXPRB = 50 };
#define _Static_assert static_assert
#define crealf(x) ((x).real())
#define cimagf(x) ((x).imag())
#define CMPLXF(x, y) cplxf((x), (y))
#define conjf(x) std::conj(x)
struct quality_row { int rb, nr; };
static bool quality_finite(float value)
{
    uint32_t bits;
    memcpy(&bits, &value, sizeof bits);
    return (bits & UINT32_C(0x7f800000)) != UINT32_C(0x7f800000);
}
static bool epoch_finite(cplxf value)
{ return quality_finite(value.real()) && quality_finite(value.imag()); }
static cplxf grid_at(const cplxf *grid, int tone)
{ if (tone < 0 || tone >= 600) { std::fprintf(stderr, "grid tone %d PCI %d\\n", tone, PCI); std::abort(); } return grid[tone]; }
'''
    structures = function(dl, 'static inline float gain_power(')
    source = dl[dl.index('struct smooth_pair {'):dl.index('/* Ganancia comun a los tres juegos')]
    source = source.replace('struct smooth_prb prb[];', 'struct smooth_prb prb[50];')
    smooth_gain = function(dl, 'static inline bool smooth_gain(')
    interpolation = function(dl, 'static cplxf crs_interp(const cplxf* h, int off, int k)')
    types = (HERE / 'seven_phy_types.inc').read_text(encoding='utf-8')
    helpers = (HERE / 'seven_phy_fw.inc').read_text(encoding='utf-8')
    cases = (HERE / 'seven_test_geometry.inc').read_text(encoding='utf-8')
    main = r'''
int main()
{
    seven_test_geometry();
    seven_test_witness();
    puts("PASS SEVEN firmware instrument synthetic");
    return 0;
}
'''
    return prefix + types + source + structures + smooth_gain + interpolation + helpers + cases + main


def run_one(temporary, bits, asan, fast):
    """Compilar y ejecutar el mismo banco con MSVC para cada ABI."""
    vc = prism_test.compiler(bits)
    name = f'seven_{bits}_' + ('asan' if asan else 'normal') + ('_fast' if fast else '')
    flags = '/O1 /Z7 /fsanitize=address' if asan else '/O2'
    if fast:
        flags += ' /fp:fast'
    stop = 'if not "%errorlevel%"=="0" exit /b 1'
    commands = ['@echo off', f'call "{vc}" >NUL', stop,
                'set CL=', 'set _CL_=',
                f'cl /nologo /std:c++17 /EHsc /utf-8 /W3 {flags} '
                f'seven_test.cpp /Fe:{name}.exe', stop,
                f'.\\{name}.exe >{name}.txt', stop]
    batch = temporary / f'{name}.cmd'
    batch.write_text('\n'.join(commands) + '\n', encoding='ascii')
    subprocess.run([str(batch)], cwd=temporary, check=True)
    output = (temporary / f'{name}.txt').read_bytes()
    expected = (b'PASS SEVEN geometry cases=22950\r\n'
                b'PASS SEVEN witness, identity, omission, duplicate, nonfinite and cleanup\r\n'
                b'PASS SEVEN firmware instrument synthetic\r\n')
    check(output == expected,
          f'Salida MSVC inesperada ABI={bits} ASan={asan} fast={fast}: {output!r}')
    print(f'PASS SEVEN MSVC={bits} ASan={int(asan)} fast={int(fast)} '
          f'SHA256={sha256(output).hexdigest()}', flush=True)
    return output


def main(root, asan):
    """Validar salida generada y casos sintenticos sin usar interfaz de radio."""
    root = root.resolve()
    check(root.is_dir() and (root / 'dual.c').is_file() and (root / 'dual-dl.c').is_file(),
          'El directorio de entrada debe contener dual.c y dual-dl.c')
    with tempfile.TemporaryDirectory(prefix='seven-fw-', ignore_cleanup_errors=True) as folder:
        temporary = Path(folder)
        app, dl = generated(root, temporary)
        print('PASS SEVEN imagen generada', sha256(app.encode()).hexdigest(),
              sha256(dl.encode()).hexdigest(), flush=True)
        (temporary / 'seven_test.cpp').write_text(c_source(dl), encoding='ascii')
        results = []
        for bits in (64, 32):
            results.append(run_one(temporary, bits, asan, False))
            results.append(run_one(temporary, bits, asan, True))
        check(all(value == results[0] for value in results),
              'Salida distinta entre ABI u opciones de punto flotante')
    print(f'PASS SEVEN PC completo ASan={int(asan)}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path, help='Directorio que contiene dual.c y dual-dl.c')
    parser.add_argument('--asan', action='store_true', help='Usar AddressSanitizer de MSVC')
    options = parser.parse_args()
    main(options.root, options.asan)
