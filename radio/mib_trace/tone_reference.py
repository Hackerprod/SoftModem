# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contraste sintetico de TONE con la rama de cuatro puertos de srsRAN 4G.

Solo compara la salida compleja del combinador con canales ya disponibles.
La referencia se lee del repositorio local y se compila en un temporal.
"""
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from truth_layout_test import body, checked


REPO = Path(__file__).resolve().parent.parent / 'microcore_rx/.temp/srsRAN_4G'
COMMIT = '9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a'
ARCHIVO = 'lib/src/phy/mimo/precoding.c'
BLOB = 'bd6dabe15637c2eb51887b45c348a1f2fc8b0059'
TONE = 'D5310A3890F2185DD0632FEC6BA7567CE9C5F8C7053711940FAB6A1431C89797'


def referencia():
    """Verificar el objeto Git y adaptar solo la sintaxis compleja de C a C++."""
    env = dict(os.environ, GIT_NO_LAZY_FETCH='1', GIT_NO_REPLACE_OBJECTS='1')
    data = subprocess.check_output(['git', '-C', str(REPO), 'show', COMMIT + ':' + ARCHIVO],
                                   env=env)
    if hashlib.sha1(b'blob ' + str(len(data)).encode('ascii') + b'\0' + data).hexdigest() != BLOB:
        raise ValueError('El objeto de srsRAN no corresponde a la revision auditada')
    funcion = body(data.decode('utf8'), 'int srsran_predecoding_diversity_csi(')
    _, rama = funcion.split('} else if (nof_ports == 4) {')
    rama, _ = rama.split('\n  } else {')
    for campo in ('real', 'imag'):
        rama, n = re.subn(r'__' + campo + r'__ (h[01][01])\b', r'\1.' + campo + '()', rama)
        if n != 16:
            raise ValueError('Cambio la lectura de los canales de referencia')
    if rama.count('conjf(') != 8:
        raise ValueError('Cambio la conjugacion de la referencia')
    return rama.replace('conjf(', 'std::conj(')


def receptor(root):
    """Extraer la tabla y las funciones de la ruta medida sin ejecutar la aplicacion."""
    dl = checked(root / 'tone/dl_rar.c', TONE)
    tabla = dl[dl.index('struct smooth_pair {'):dl.index('struct smooth_prb {')]
    firmas = ('static bool quality_finite(',
              'static inline void sfbc_soft(cplxf r0, cplxf r1, cplxf x, cplxf y, '
              'float soft[4], bool normalize)\n{',
              'static inline bool smooth_gain(', 'static inline bool tone_gain(',
              'static inline bool tone_gains(', 'static inline void smooth_soft(',
              'static inline void tone_soft(')
    return tabla + ''.join(body(dl, firma) for firma in firmas)


CABECERA = r"""
#include <algorithm>
#include <cmath>
#include <complex>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <new>

#define _Static_assert static_assert
using cplxf = std::complex<float>;
using cf_t = cplxf;
static_assert(std::numeric_limits<float>::is_iec559 && sizeof(float) == 4);
static float crealf(cplxf z) { return z.real(); }
static float cimagf(cplxf z) { return z.imag(); }
#ifdef M_SQRT2
#undef M_SQRT2
#endif
constexpr float M_SQRT2 = 1.4142135623730950488f;

static int referencia(const cf_t y[1][4], const cf_t h[4][1][4], cf_t x[4][1], float csi[1][4])
{
    constexpr int nof_rxant = 1, nof_symbols = 4;
    constexpr float scaling = 1.0f;
    int i;
"""


BANCO = r"""
/* Fijar el orden de cada componente independientemente del compilador. */
static uint32_t estado = 23;
static float valor()
{
    estado = estado * 1664525U + 1013904223U;
    return int(estado >> 16) / 16384.0f - 2.0f;
}

static cplxf muestra()
{
    return {valor(), valor()};
}

static float error_relativo(cplxf obtenido, cplxf esperado)
{
    return std::abs(obtenido - esperado) / std::max(1.0f, std::abs(esperado));
}

int main()
{
    constexpr int tandas = 32768;
    constexpr float limite = 2e-6f;
    float minima = std::numeric_limits<float>::max(), maximo = 0.0f;
    unsigned total = 0, fallos = 0, signo = 0, ganancias = 0;
    for (int tanda = 0; tanda < tandas; ++tanda) {
        cf_t y[1][4], h[4][1][4], x[4][1];
        float csi[1][4];
        for (int k = 0; k < 4; ++k) {
            y[0][k] = muestra();
            for (int n = 0; n < 4; ++n) h[n][0][k] = muestra();
        }
        if (referencia(y, h, x, csi) != 1) return 1;
        for (int p = 0; p < 2; ++p) {
            const int a = 2 * p, b = a + 1;
            /* Activar explicitamente el miembro de medida de la union en C++17. */
            smooth_dual par = {{}};
            auto *t = new (&par.tone) tone_pair{
                h[p][0][a], h[p][0][b], h[p + 2][0][a], h[p + 2][0][b]
            };
            if (!tone_gains(t)) return 2;
            const cplxf r0 = y[0][a], r1 = y[0][b];
            float control[4], real[4], invertido[4], cruzado[4];
            tone_soft(&par, r0, r1, control, real, true);

            /* Cada negativo altera un solo factor y conserva las mismas entradas. */
            std::swap(t->gain0, t->gain1);
            tone_soft(&par, r0, r1, control, cruzado, true);
            std::swap(t->gain0, t->gain1);
            t->ya = -t->ya;
            t->yb = -t->yb;
            tone_soft(&par, r0, r1, control, invertido, true);

            for (int q = 0; q < 2; ++q) {
                const int j = a + q, k = 2 * q;
                const float potencia = csi[0][j];
                if (!std::isfinite(potencia) || !(4.0f * potencia > 1e-9f)) return 3;
                minima = std::min(minima, potencia);
                const cf_t esperado = x[j][0] / M_SQRT2;
                const float e = error_relativo({real[k], real[k + 1]}, esperado);
                const float s = error_relativo({invertido[k], invertido[k + 1]}, esperado);
                const float g = error_relativo({cruzado[k], cruzado[k + 1]}, esperado);
                if (!std::isfinite(e) || !std::isfinite(s) || !std::isfinite(g)) return 4;
                maximo = std::max(maximo, e);
                ++total;
                fallos += e > limite;
                signo += s > limite;
                ganancias += g > limite;
            }
        }
    }
    std::printf("tandas=%d salidas=%u fallos=%u potencia_minima=%.9g error_maximo=%.9g "
                "signos_detectados=%u ganancias_detectadas=%u\n",
                tandas, total, fallos, minima, maximo, signo, ganancias);
    return total == 4 * tandas && !fallos && signo && ganancias ? 0 : 5;
}
"""


def ejecutar(root):
    """Compilar en un temporal sin tiempo limite y propagar los fallos al proceso."""
    codigo = CABECERA + referencia() + '\n}\n' + receptor(root) + BANCO
    finder = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    vc = subprocess.check_output([str(finder), '-latest', '-products', '*', '-requires',
                                  'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
                                  '-find', 'VC/Auxiliary/Build/vcvars64.bat'], text=True).strip()
    if not Path(vc).is_file():
        raise RuntimeError('Se necesita MSVC x64')
    with tempfile.TemporaryDirectory() as directorio:
        tmp = Path(directorio)
        (tmp / 'banco.cpp').write_text(codigo, encoding='utf8')
        (tmp / 'banco.cmd').write_text(
            '@echo off\ncall "' + vc + '" >NUL\nif errorlevel 1 exit /b 1\n'
            'set CL=\nset _CL_=\n'
            'cl /nologo /O2 /std:c++17 /fp:strict /EHsc /W3 /utf-8 banco.cpp /Fe:banco.exe\n',
            encoding='ascii')
        subprocess.run([str(tmp / 'banco.cmd')], cwd=tmp, check=True)
        subprocess.run([str(tmp / 'banco.exe')], cwd=tmp, check=True)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Uso de tone_reference.py con la ruta base de compilacion')
    ejecutar(Path(sys.argv[1]).resolve())
