# SPDX-License-Identifier: AGPL-3.0-or-later
"""Generar MIDPOINT desde DUAL conservando TWIN salvo el disparo de SI."""
from itertools import combinations
from pathlib import Path
import sys

from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_gap import once
import make_twin


TWIN_SHA256 = 'aea46c56d460b14fa52ecf07947034b718cbbfbb17e28abf820808966433accb'
TWIN_DL_SHA256 = 'e383dd227741450274d0a85ebb393f0b2d51f5ef7de57fe4542224ffaeb32bc1'
MIDPOINT_SHA256 = '187c8d008da1e3c76e28598722e2161e1f135daaf29a369750f06530df94118e'
MIDPOINT_DL_SHA256 = TWIN_DL_SHA256


def midpoint(text):
    """Centrar solo la peticion de captura, sin mover la rejilla ni la marca real."""
    app = make_twin.twin(text)
    checked(encoded(app), TWIN_SHA256, 'TWIN app_main.c')
    read = make_twin.section(app, 'static void read_cfi(', 'struct trace {')
    before = '        if (!capture(s, at - 20 * us, false, &b, &t)) continue;'
    after = '''        /* La ruta sin sondeo de capture usa ESP_SDR_RATE_16MSPS.
         * Repartir el sobrante del banco por igual a ambos lados de un ms.
         * La marca t de la captura sigue siendo la base del ajuste de prefijo. */
        enum {
            midpoint_per_us = 16,
            midpoint_spare = burst_n - 1000 * midpoint_per_us,
            midpoint_divisor = 2 * midpoint_per_us,
            midpoint_cycles = midpoint_spare * us / midpoint_divisor
        };
        _Static_assert(us == 240 && ms == 1000 * us && us % midpoint_per_us == 0,
                       "MIDPOINT requiere ciclos enteros por muestra a 240 MHz");
        _Static_assert(1000 * midpoint_per_us * 24 == 15360 * 25,
                       "MIDPOINT requiere la relacion de entrada del receptor");
        _Static_assert(burst_n == 16380 && cp_span == 400 && midpoint_spare > 0,
                       "MIDPOINT requiere el banco y la busqueda de prefijo verificados");
        _Static_assert(midpoint_spare % 2 == 0 && midpoint_spare * us % midpoint_divisor == 0,
                       "MIDPOINT requiere dos margenes iguales en muestras y ciclos");
        if (!capture(s, at - midpoint_cycles, false, &b, &t)) continue;'''
    return once(app, read, once(read, before, after))


def downlink(text):
    """Exigir exactamente los mismos bytes de la cadena de decodificacion de TWIN."""
    dl = make_twin.downlink(text)
    checked(encoded(dl), TWIN_DL_SHA256, 'TWIN dl_rar.c')
    return dl


def stage(args):
    """Rechazar alias y verificar todos los bytes antes de escribir los dos destinos."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para MIDPOINT')
    app = midpoint(source(src, DUAL_SHA256))
    phy = downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), MIDPOINT_SHA256, 'MIDPOINT app_main.c')
    dl_bytes = checked(encoded(phy), MIDPOINT_DL_SHA256, 'MIDPOINT dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
