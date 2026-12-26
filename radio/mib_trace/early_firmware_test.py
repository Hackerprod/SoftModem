# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compilar el nucleo EARLY en MSVC y barrer geometria LTE sintetica."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import tempfile

import early_phy


HERE = Path(__file__).resolve().parent


def check(ok, message):
    """Detener el banco ante una condicion falsa."""
    if not ok:
        raise ValueError(message)


def c_source():
    """Ensamblar los includes reales con complejos sinteticos portables."""
    header = r'''#include <cassert>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <climits>
#include <limits>
#pragma warning(disable:4201)
using std::memcpy; using std::memset;
using std::isfinite; using std::lround; using std::lroundf;
using std::fabs;
using cplxf = std::complex<float>;
#define crealf(x) std::real(x)
#define cimagf(x) std::imag(x)
#define conjf(x) std::conj(x)
#define fabsf(x) std::fabs(x)
#define CMPLXF(r,i) cplxf((float)(r),(float)(i))
#define quality_finite(x) std::isfinite(x)
enum { NFFT = 1024, NUSED = 600, NSYM = 14, NCRS = 100, MAXPRB = 110,
       RS_UP = 24, RS_DOWN = 25, SLOT_LEN = 7680, PCI = 0 };
struct quality_row { int rb, nr, cfi; };
struct quality_moments { float sum_abs, sum_sq; int n; };
struct smooth_pair { cplxf x, y; float gain; };
struct smooth_dual { smooth_pair a, b; };
struct smooth_prb { smooth_dual data[6], crs[4]; };
struct smooth_table { cplxf h[4][NCRS]; smooth_prb prb[50]; };
struct epoch_work {
    cplxf ref[NCRS];
    union {
        struct { int k[NCRS]; float buf[2 * (MAXPRB - NCRS / 2 + NCRS)]; };
        cplxf samples[2][NCRS];
    };
    epoch_work() {}
};
static smooth_table test_table;
static epoch_work test_work;
static cplxf test_grid[NFFT], test_td[NFFT];
struct dl_control_crs { int first_cached_symbol; const cplxf *data[2]; };
static bool epoch_finite(cplxf x) { return std::isfinite(std::real(x)) && std::isfinite(std::imag(x)); }
static int grid_bin(int sc) { return sc < 300 ? NFFT - 300 + sc : sc - 300 + 1; }
static cplxf grid_at(const cplxf *grid, int sc) { return grid[grid_bin(sc)]; }
static void sym_offsets(int *off)
{
    for (int sl=0; sl<2; sl++) { int p=0; for (int s=0; s<7; s++) {
        p += s == 0 ? 80 : 72; off[sl*7+s] = sl*SLOT_LEN+p; p += NFFT;
    }}
}
static void demod_full_symbol(const uint32_t *, int, int, int, cplxf *, bool);
static void crs_ref(int, int, int, cplxf *, int *, float *);
static bool pdsch_has_crs(int s) { return s==0 || s==1 || s==4 || s==7 || s==8 || s==11; }
static bool pdsch_has_central_signals(int sf, int s) { return sf==5 && s>=5 && s<=6; }
static float gain_power(const smooth_pair *p)
{
    return std::norm(p->x) + std::norm(p->y);
}
static bool smooth_gain(smooth_pair *p)
{
    float power = gain_power(p); if (!std::isfinite(power) || power < 0) return false;
    p->gain = power > 1e-9f ? 2.0f / power : 0.0f; return true;
}
static void smooth_soft(const smooth_pair *, cplxf, cplxf, float[4]);
static void sfbc_soft(cplxf, cplxf, cplxf, cplxf, float[4], bool);
static void demod_full_symbol(const uint32_t *, int, int, int, cplxf *out, bool)
{
    for (int i=0; i<NFFT; i++) out[i] = CMPLXF(0,0);
    for (int i=0; i<NUSED; i++) out[grid_bin(i)] = CMPLXF(2,0);
}
static void crs_ref(int, int, int, cplxf *ref, int *k, float *buf)
{
    const int shift = (PCI + 3) % 6;
    for (int i=0; i<NCRS; i++) { ref[i]=CMPLXF(1,0); k[i]=6*i+shift; }
    memset(buf, 0, sizeof(float) * 2 * (MAXPRB - NCRS/2 + NCRS));
}
static void init_fixture(smooth_table *table, cplxf *grid, float level)
{
    for (int i=0; i<NFFT; i++) grid[i]=CMPLXF(0,0);
    for (int sc=0; sc<NUSED; sc++) grid[grid_bin(sc)]=CMPLXF(level,0);
    for (int p=0; p<4; p++) for (int i=0; i<NCRS; i++) table->h[p][i]=CMPLXF(1,0);
    for (int rb=0; rb<50; rb++) for (int kind=0; kind<2; kind++) {
        smooth_dual *pairs = kind ? table->prb[rb].crs : table->prb[rb].data;
        int count=kind ? 4 : 6;
        for (int i=0; i<count; i++) {
            pairs[i].a.x=pairs[i].b.x=CMPLXF(1,0);
            pairs[i].a.y=pairs[i].b.y=CMPLXF(1,0);
            pairs[i].a.gain=pairs[i].b.gain=1;
        }
    }
}
'''
    fw = (HERE / 'early_phy_fw.inc').read_text(encoding='ascii')
    check(fw.count('fail:\n') == 2, 'Cambio inesperado en las salidas de fallo EARLY')
    prepare_mark = 'static bool early_prepare(const uint32_t *words, int n, int start,\n'
    confirm_mark = 'static bool early_confirm(struct epoch_work *work, const struct quality_row *q,\n'
    check(fw.count(prepare_mark) == 1 and fw.count(confirm_mark) == 1,
          'Firmas EARLY distintas para el test de C++')
    fw = fw.replace('    const int cached = 4 - control->first_cached_symbol;',
                    '    {\n    const int cached = 4 - control->first_cached_symbol;', 1)
    fail_body = 'fail:\n    early_current.fault = true;\n    return false;\n}'
    fw = fw.replace(fail_body, '    }\nEARLY_PREP_FAIL:\n    early_current.fault = true;\n    return false;\n}', 1)
    confirm_start = '    if (!early_current.active || !early_current.ready || early_current.confirmed ||\n'
    fw = fw.replace(confirm_start, '    {\n' + confirm_start, 1)
    fw = fw.replace(fail_body, '    }\nfail:\n    early_current.fault = true;\n    return false;\n}', 1)
    fw = fw.replace('EARLY_PREP_FAIL:', 'fail:', 1)
    return (header + '#include "early_phy_types.inc"\n' + fw + '\n'
            + '#include "early_test_geometry.inc"\n'
            + '#include "early_test_edges.inc"\n'
            + '''int main()
{
    early_geometry_test();
    early_edges_test();
    puts("PASS EARLY PC aislado");
    return 0;
}
''')


def compiler(bits=64):
    """Localizar la configuracion MSVC para el ABI seleccionado."""
    program_files = os.environ.get('ProgramFiles(x86)')
    check(program_files is not None, 'No esta definido ProgramFiles(x86)')
    finder = Path(program_files) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    vc = subprocess.check_output([
        str(finder), '-latest', '-products', '*', '-requires',
        'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
        '-find', f'VC/Auxiliary/Build/vcvars{bits}.bat'], text=True).strip()
    check(Path(vc).is_file(), f'Falta MSVC de {bits} bits')
    return vc


def main(source):
    """Verificar la transformacion y ejecutar el banco sin hardware."""
    original = source.read_text(encoding='utf-8')
    transformed = early_phy.transform(original)
    check('#include "early_phy_fw.inc"' not in transformed and
          '#include "early_phy_types.inc"' not in transformed,
          'EARLY debe quedar integrado en el staging')
    check('const bool choose_b = late && (late->flags & LATE_B);' in transformed,
          'La seleccion original de B cambio')
    check('local_b.x += (d0 + d1) * ratio;' in transformed and
          'early_digest_pair(p, r0, r1, weight, bits_b)' in transformed,
          'Falta la correccion local o el testigo de entradas')
    print('PASS EARLY transform bytes=' + str(len(transformed)) +
          ' sha256=' + sha256(transformed.encode('utf-8')).hexdigest(), flush=True)
    with tempfile.TemporaryDirectory(prefix='early-pc-', ignore_cleanup_errors=True) as folder:
        tmp = Path(folder)
        (tmp / 'early_test.cpp').write_text(c_source(), encoding='ascii')
        vc = compiler(64)
        batch = tmp / 'run.cmd'
        batch.write_text('\n'.join((
            '@echo off', f'call "{vc}" >NUL', 'if errorlevel 1 exit /b 1',
            'set CL=', 'set _CL_=',
            f'cl /nologo /TP /std:c++17 /EHsc /W4 /WX /I"{HERE}" "{tmp / "early_test.cpp"}" /Fe:"{tmp / "early_test.exe"}" >"{tmp / "build.txt"}" 2>&1',
            'if errorlevel 1 (type "' + str(tmp / 'build.txt') + '" & exit /b 1)',
            f'"{tmp / "early_test.exe"}" >"{tmp / "result.txt"}"',
            'if errorlevel 1 exit /b 1')) + '\n', encoding='ascii')
        subprocess.run([str(batch)], cwd=tmp, check=True)
        output = (tmp / 'result.txt').read_bytes()
        expected = (b'PASS EARLY geometria=1275 y limites DC\r\n'
                    b'PASS EARLY dispersion, digest, estados y rechazos\r\n'
                    b'PASS EARLY PC aislado\r\n')
        check(output == expected, f'Salida PC inesperada: {output!r}')
        print('PASS EARLY MSVC64 SHA256=' + sha256(output).hexdigest(), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='downlink PRISM generado')
    main(parser.parse_args().source)
