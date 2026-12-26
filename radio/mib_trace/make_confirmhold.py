# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera CONFIRMHOLD sin alterar el calendario continuo de SCRATCHHOLD."""
from itertools import combinations
from pathlib import Path
import sys

from make_confirm import DL_SHA256, DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
import make_epoch
from make_gap import once
import make_scratch
from make_scratchhold import scratchhold
import make_span


SCRATCHHOLD_SHA256 = 'a7f07205636b6107708d131b1076a851c9c762dd5af5e8ea9f4d4d61fd8c739b'
CONFIRMHOLD_SHA256 = '27af3e908f183d99837631687a13e8ef507bea57bac7f3345b094005e319dc1c'


def check_schedule(app):
    """Exigir ocho plazas crudas y 48 parejas en B con la paridad de s8 de SPAN."""
    required = (
        'enum { PHASE_BLOCK = 8, PHASE_CAPACITY = 104 };',
        'enum { ANCHOR_CAL = 8 };',
        'static int late_arm(int i)\n{\n    return i >= ANCHOR_CAL;\n}',
        '    anchor_run->b[i] = 1;',
        make_epoch.SCHEDULE,
        make_span.ASSIGNMENT,
        make_epoch.CHECKS.replace('@CAPACITY@', '104'),
        make_scratch.POOL + make_span.report(False),
    )
    if any(app.count(item) != 1 for item in required):
        raise ValueError('Calendario o reservas de SCRATCHHOLD distintos')
    if any(item in app for item in ('TR1', 'truth_', 'parity11')):
        raise ValueError('Observador o paridad ajenos a SCRATCHHOLD')


def confirmhold(text):
    """Ceder un tick tras cada Y1, incluso si falla la salida o se cierra la ronda."""
    base = scratchhold(text)
    checked(encoded(base), SCRATCHHOLD_SHA256, 'SCRATCHHOLD app_main.c')
    check_schedule(base)
    # La espera pertenece al informe final y nunca al bucle de adquisicion.
    loop = '            for (int i = 0; i < phase_count; i++)'
    emit = '                if (!y1_emit(i, round)) errors++;\n'
    return once(base, loop + '\n' + emit,
                loop + ' {\n' + emit + '                vTaskDelay(1);\n            }\n')


def stage(args):
    """Validar ambos resultados y descartar destinos que compartan el mismo archivo."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    app = confirmhold(source(src, DUAL_SHA256))
    phy = make_scratch.downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), CONFIRMHOLD_SHA256, 'CONFIRMHOLD app_main.c')
    dl_bytes = checked(encoded(phy), DL_SHA256, 'SCRATCHHOLD dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
