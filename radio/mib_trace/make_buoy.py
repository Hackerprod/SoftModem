# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prestar memoria de adquisicion al observador FOCAL tras copiar la seleccion."""
from itertools import combinations
from pathlib import Path
import re
import sys

from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
import make_focal
from make_gap import once
from make_solo import fragment
from make_twin import section


BUOY_SHA256 = '04110fccf638e164a237e568859e1392195a93999cdf270e0f1835182c688ad0'
BUOY_DL_SHA256 = make_focal.FOCAL_DL_SHA256
HEADER_DIR = Path('src/apps/cell_scan/main')
HEADERS = {
    'anchor.h': '4cd7a7ca14f957f4a377b9109e02aed0e81a42382a631ebffd644225b32ae4d4',
    'consensus.h': '3256e8e07dcac4709aaf672d4ad7f45fe332dc0ce1daa0bc2b34b6f7393e85ac',
}


def lifetime(app):
    """Exigir la seleccion por valor y el cierre aun sin entrada a read_cfi."""
    receive = section(app, 'static void receive(', 'static void command(')
    order = ('observe(b.words, t, &arms[0]);', 'select_normalized(s);',
             'const struct group *g = &s->selected;', 'g = &weak_best.candidate;',
             'read_mib(s, g, khz, cfo, first_arm);', 'report(s);',
             'discard(anchors, sizeof(anchors));')
    if any(receive.count(call) != 1 for call in order) or any(
            receive.index(a) >= receive.index(b) for a, b in zip(order, order[1:])):
        raise ValueError('Orden de seleccion o cierre incompatible con BUOY')
    select = section(app, 'static void select_normalized(', 'static void observe(')
    mib = section(app, 'static void read_mib(', '#include "esp_rom_crc.h"')
    if (len(re.findall(r'\banchors\b', app)) != 3 or
            app.count('anchors[s->candidates++] = (anchor_t)') != 1 or
            select.count('anchor_choose(&s->selected,') != app.count('anchor_choose(') or
            select.count('consensus_seed(') != app.count('consensus_seed(') or
            app.count('read_mib(') != 2 or app.count('read_cfi(') != 2 or
            mib.count('if (s->regs) read_cfi(') != 1 or
            mib.count('if (stop_mib_after_si) break;') != 1):
        raise ValueError('Uso de anclas o entrada al prestamo incompatible con BUOY')


def wire(original):
    """Conservar F1 y sus enlaces. Sin prestamo solo cabe el cierre con error."""
    code = once(original, 'F1_ROWS * sizeof focal_points[0]', 'F1_ROWS * BUOY_ROW')
    code = once(code, '    if ((unsigned)t >= TWIN_SLOTS) return false;',
                '''    const unsigned char *x = buoy_slot(t, 0), *y = buoy_slot(t, 1);
    if (!x || !y) return false;''')
    code = once(code, '    const uint8_t *x = focal_points[t][0], *y = focal_points[t][1];\n', '')
    check = '    if (group >= F1_COUNT || round > 1) return false;'
    code = once(code, check, check + '''
    const size_t bytes = F1_ROWS * BUOY_ROW;
    const unsigned char *rows = buoy_slice(group * bytes, bytes);
    if (!rows) return false;''')
    rows = section(code, '    for (unsigned k = 0; k < F1_ROWS; k++) {', '    y1_le(packet + C1_BODY')
    code = once(code, rows, '    memcpy(packet + 8, rows, bytes);\n')
    return once(code, 'if (parents == C1_COUNT) {', 'if (buoy_active && parents == C1_COUNT) {')


def buoy(text):
    """Cambiar solo el almacenamiento de la primaria y la vista usada al emitir."""
    app = make_focal.focal(text)
    checked(encoded(app), make_focal.FOCAL_SHA256, 'FOCAL app_main.c')
    lifetime(app)
    memory = fragment('focal_memory_fw.inc')
    borrowed = fragment('buoy_memory_fw.inc')
    valid = section(memory, 'static bool focal_valid(', 'static int focal_capture(')
    if borrowed.count(valid) != 1:
        raise ValueError('Cambio en la validacion de la primaria FOCAL')
    app = once(app, memory, borrowed)
    app = once(app, '    focal_clear();\n    struct coast_history history = {0};',
               '    buoy_begin();\n    struct coast_history history = {0};')
    original = fragment('focal_wire_fw.inc')
    app = once(app, original, wire(original))
    if ('focal_points' in app or app.count('buoy_begin();') != 1 or
            app.count('focal_clear();') != 1 or app.count('vTaskDelay(PACED_TICKS);') != 6):
        raise ValueError('Reserva, cierre o calendario incompatible con BUOY')
    return app


def downlink(text):
    """Reutilizar exactamente la fuente de recepcion generada para FOCAL."""
    dl = make_focal.downlink(text)
    checked(encoded(dl), make_focal.FOCAL_DL_SHA256, 'FOCAL dl_rar.c')
    return dl


def stage(args):
    """Verificar las fuentes, ambos lectores de anclas y los destinos antes de escribir."""
    paths = [Path(arg).resolve() for arg in args]
    if len(paths) != 4 or (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    headers = [src.parent / HEADER_DIR / name for name in HEADERS]
    all_paths = paths + headers
    existing = [path for path in all_paths if path.exists()]
    if (len(set(all_paths)) != len(all_paths) or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Ruta compartida por entradas o destinos de BUOY')
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para BUOY')
    for header in headers:
        if not header.is_file():
            raise ValueError('Falta la cabecera de adquisicion ' + header.name)
        checked(header.read_bytes(), HEADERS[header.name], header.name)
    app = buoy(source(src, DUAL_SHA256))
    phy = downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), BUOY_SHA256, 'BUOY app_main.c')
    dl_bytes = checked(encoded(phy), BUOY_DL_SHA256, 'BUOY dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
