# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba en PC los filtros reales de BOUNDARY y TONE sobre entradas sinteticas.

El ensayo empieza con los canales y rejillas ya disponibles. No ejecuta ADC, FFT,
generacion de secuencias LTE, adaptacion de tasa, turbo, CRC ni la placa. MSVC
con /fp:strict y sin contraccion permite comparar las dos rutas en el mismo
entorno. El resultado no prueba identidad binaria con el compilador Xtensa.
"""
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import make_tone


HERE = Path(__file__).resolve().parent
BASE_DL = '8c8f0d9ac7817ec85826deb58e866a309abce15a90733a007b81969c69d663cf'
BASE_APP = '868e93109ad822378d360b14cc8d23552c4e5859cd7cc190175ad72c868b39f2'


def sources(root):
    """Anclar la referencia y regenerar TONE en un temporal sin tocar staging."""
    dl = (root / 'boundary/dl_rar.c').read_bytes()
    app = (root / 'boundary/app_main.c').read_bytes()
    if sha256(dl).hexdigest() != BASE_DL or sha256(app).hexdigest() != BASE_APP:
        raise ValueError('La referencia de BOUNDARY no coincide con la auditada')
    with tempfile.TemporaryDirectory() as d:
        main_path, dl_path = Path(d) / 'app_main.c', Path(d) / 'dl_rar.c'
        make_tone.stage([root / 'dual.c', root / 'dual-dl.c', main_path, dl_path])
        if main_path.read_bytes() != app:
            raise ValueError('Cambio la aplicacion')
        candidate = dl_path.read_bytes()
        staged = root / 'tone'
        if staged.exists():
            for path in (main_path, dl_path):
                if (staged / path.name).read_bytes() != path.read_bytes():
                    raise ValueError('No coincide con el archivo preparado ' + path.name)
        print('TONE SHA256', sha256(candidate).hexdigest(), 'staging', staged.exists(), flush=True)
    return (dl.decode('utf8').replace('\r\n', '\n'),
            candidate.decode('utf8').replace('\r\n', '\n'))


def section(text, first, stop):
    """Extraer el intervalo completo y abortar si los limites son ambiguos."""
    if text.count(first) != 1:
        raise ValueError('Inicio ausente o ambiguo ' + first)
    start = text.index(first)
    return text[start:text.index(stop, start + len(first))]


def function(text, signature):
    """Extraer una funcion completa con cierre a margen izquierdo."""
    return section(text, signature, '\n}') + '\n}\n'


def extract(text, modern):
    """Conservar la preparacion, la renovacion, los filtros y las mediciones."""
    code = text[:text.index('#include <errno.h>')]
    code += section(text, 'static void crs_ref(int ns,', '/* Full onboard PDSCH decode')
    code += section(text, 'static bool pdsch_has_crs(', 'static int pdsch_turbo(')
    code += function(text, 'static cplxf crs_interp(const cplxf* h,')
    code += function(text, 'static inline void sfbc_soft(cplxf r0, cplxf r1, cplxf x, '
                           'cplxf y, float soft[4], bool normalize)\n{')
    code += section(text, 'struct quality_row {', 'static int pdsch_decode(')
    # El contenedor de PC posee el maximo de PRB y objetos complejos C++ vivos.
    code = code.replace(' __attribute__((noinline))', '')
    code = code.replace('struct smooth_prb prb[];', 'struct smooth_prb prb[NUSED / 12];')
    code = code.replace('_Static_assert(', 'static_assert(').replace('_Alignof(', 'alignof(')
    code = code.replace('static void batch_erase(void *data, size_t bytes);', '')
    demap = section(text, 'static int pdsch_decode(', '/* finalize dematch -> decoder input */')
    # El banco da las rejillas completas y solo ejercita SI con cuatro puertos.
    # Se omiten las rutas sin tabla, la memoria de placa y el dematching posterior.
    prepare = section(demap, 'if (!smooth_prepare(', ') {') + ') return -EDOM;'
    loop = section(demap, 'bool is_crs = pdsch_has_crs(l);', 'int cached_index =')
    loop += 'const cplxf *grid = input.grid[l];\n'
    loop += section(demap, 'const bool in_tail =', '} else if (FOUR_PORTS)')
    loop += 'observe(out, *table, *p, l, first, kabs, pair, bits, bits_b, late != nullptr);\n}\n'
    loop += section(demap, 'pair++;', '} else {') + '}\n'
    loop += section(demap, 'for (int bi=0; bi<nbits; bi++){', 'while (rm_isdummy(')
    loop += section(demap, '/* IEEE binary32 magnitude', 'if (wb[jp]==')
    loop += 'out.pairs.back().llr[bi] = llr; out.pairs.back().quantized[bi] = lv;\n'
    loop += section(demap, 'kidx_in++;', 'if (work) batch_erase(')
    loop += demap[demap.index('if (smt && ((unsigned)slots_b[0].n'):]

    template = (HERE / 'tone_equivalence_run.inc').read_text(encoding='ascii')
    template = template.replace('// ASSIGN', section(demap, 'const bool choose_b =', '\n'))
    loop = loop.replace('_Static_assert(', 'static_assert(')
    template = template.replace('// PREPARE', prepare).replace('// PROCESS', loop)
    return '#define TONE ' + str(int(modern)) + '\n' + code + template + '\n#undef TONE\n'


def run(root):
    """Usar MSVC x64 en un temporal y propagar cualquier fallo sin limite de tiempo."""
    old, new = sources(root)
    finder = Path(os.environ['ProgramFiles(x86)']) / 'Microsoft Visual Studio/Installer/vswhere.exe'
    vc = subprocess.check_output([str(finder), '-latest', '-products', '*', '-requires',
                                  'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
                                  '-find', 'VC/Auxiliary/Build/vcvars64.bat'], text=True).strip()
    if not Path(vc).is_file():
        raise RuntimeError('Se necesita MSVC x64')
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        (tmp / 'boundary.inc').write_text(extract(old, False), encoding='utf8')
        (tmp / 'tone.inc').write_text(extract(new, True), encoding='utf8')
        (tmp / 'check.cpp').write_bytes((HERE / 'tone_equivalence.inc').read_bytes())
        (tmp / 'check.cmd').write_text(
            '@echo off\ncall "' + vc + '" >NUL\nif errorlevel 1 exit /b 1\n'
            'set CL=\nset _CL_=\n'
            'cl /nologo /std:c++20 /permissive- /EHsc /utf-8 /O2 /W3 /fp:strict '
            'check.cpp /Fe:check.exe\n', encoding='ascii')
        subprocess.run([str(tmp / 'check.cmd')], cwd=tmp, check=True)
        subprocess.run([str(tmp / 'check.exe')], cwd=tmp, check=True)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('Uso: python -B tone_equivalence.py RUTA_DE_COMPILACION')
    run(Path(sys.argv[1]).resolve())
