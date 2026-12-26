# SPDX-License-Identifier: AGPL-3.0-or-later
"""Extender BUOY con medidas PRISM sin alterar decisiones ni calendario."""
from itertools import combinations
from pathlib import Path
import sys

import make_buoy
from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_gap import once
from make_solo import fragment
from make_twin import section

PRISM_SHA256 = '0fd4c9cac4786bf9a870a7e116400861cdeb5b4509e36dd9297e52beba0e32f8'
PRISM_DL_SHA256 = 'fffb2588cdc089580aef46f7673f2316a137d47254eda3141abb0d36e2ecf684'


def app(text):
    """Sustituir el observador de BUOY y anotar fallos sin repetir predicados."""
    out = make_buoy.buoy(text)
    out = once(out, fragment('focal_types_fw.inc'), fragment('prism_types_fw.inc'))
    out = once(out, fragment('buoy_memory_fw.inc'), fragment('prism_memory_fw.inc'))
    out = once(out, '    buoy_begin();', '    prism_begin();')
    out = once(out, '    focal_clear();', '    prism_clear();')
    if out.count('focal_capture(') != 2:
        raise ValueError('Llamadas de captura BUOY cambiaron')
    out = out.replace('focal_capture(', 'prism_capture(')
    old_wire = make_buoy.wire(fragment('focal_wire_fw.inc')).replace('focal_clear();', 'prism_clear();')
    out = once(out, old_wire, fragment('prism_wire_fw.inc'))
    out = once(out, 'focal_report(links, count, errors);',
               'prism_report(links, count, errors);')
    out = once(out,
        '    packet[3] = join_inverse;\n    const bool calibrate = pair < 2 * ANCHOR_CAL;',
        '    packet[3] = join_inverse;\n'
        '    if (pair >= 16 && pair < 16 + ANCHOR_CAL) packet[64] = data->reserved[pair - 16];\n'
        '    const bool calibrate = pair < 2 * ANCHOR_CAL;')

    source = section(out, 'static bool coast_source(', '\n/* Calibrar con la suma original')
    changed = source
    before = '''    if (!valid_slot || !p || p->rc || p->len < 0 || (size_t)p->len > sizeof p->payload ||
        p->six || p->five > 7 || ph->veto || !ph->ok || !ph->work || ph->phase != phase ||
        ph->arm != phase_mode - 2 || ph->rv != (ph->grant ? join_rv(phase) : -1) ||
        ph->step != (!i ? 0 : measured ? 6 : 2) || (i ? ph->dt <= 0 : ph->dt != 0) ||
        ph->grant != j->trust || ph->crc != ph->uper || ph->crc != j->accepted ||
        j->mix != !measured || (j->used && (measured || !(i & 1) || !ph->grant)) ||
        (measured && (join_state.current || join_state.k)) || twin_active ||
        quality_current || smooth_current || late_current || epoch_current ||
        !gain_valid(i, r)) return false;'''
    after = '''    if (!valid_slot || !p || p->rc || p->len < 0 || (size_t)p->len > sizeof p->payload ||
        p->six || p->five > 7 || ph->veto || !ph->ok || !ph->work || ph->phase != phase ||
        ph->arm != phase_mode - 2 || ph->rv != (ph->grant ? join_rv(phase) : -1)) {
        prism_diag_set(i, 1);
        return false;
    }
    if (ph->step != (!i ? 0 : measured ? 6 : 2) || (i ? ph->dt <= 0 : ph->dt != 0)) {
        prism_diag_set(i, 2);
        return false;
    }
    if (ph->grant != j->trust || ph->crc != ph->uper || ph->crc != j->accepted ||
        j->mix != !measured || (j->used && (measured || !(i & 1) || !ph->grant)) ||
        (measured && (join_state.current || join_state.k)) || twin_active ||
        quality_current || smooth_current || late_current || epoch_current || !gain_valid(i, r)) {
        prism_diag_set(i, 3);
        return false;
    }'''
    changed = once(changed, before, after)
    changed = once(changed, '    if (!ph->grant) return coast_absent(i, p);',
        '''    if (!ph->grant) {
        const bool absent = coast_absent(i, p);
        if (!absent) prism_diag_set(i, 4);
        return absent;
    }''')
    ret = '''    return g >= 1 && g <= 3 && p->five == (1U << (g - 1)) &&
           (!normalized || normalized == g) && (!raw || raw == g) &&
           si_used_rv == ph->rv && twin_source(i, true, p) && coast_quality(i) &&
           (!measured || p->equal);'''
    ret2 = '''    if (!(g >= 1 && g <= 3 && p->five == (1U << (g - 1)) &&
          (!normalized || normalized == g) && (!raw || raw == g))) {
        prism_diag_set(i, 5);
        return false;
    }
    if (si_used_rv != ph->rv || !twin_source(i, true, p) || !coast_quality(i) ||
        (measured && !p->equal)) {
        prism_diag_set(i, 6);
        return false;
    }
    return true;'''
    changed = once(changed, ret, ret2)
    out = once(out, source, changed)
    out = once(out,
        '    if (phase_rows[i].grant && !coast_origin(history, i, p->origin)) ok = false;',
        '    if (phase_rows[i].grant && !coast_origin(history, i, p->origin)) {\n'
        '        prism_diag_set(i, 7);\n        ok = false;\n    }')
    out = once(out,
        '            if (!coast_valid(i, &history)) {\n                errors++;\n'
        '                if (i < ANCHOR_CAL) {\n                    twin_data()->calibration[i] = TWIN_FAULT;',
        '            if (!coast_valid(i, &history)) {\n                errors++;\n'
        '                if (i < ANCHOR_CAL) {\n'
        '                    prism_diag_set(i, PRISM_DIAG_CLOSE);\n'
        '                    twin_data()->calibration[i] = TWIN_FAULT;')
    return out


def downlink(text):
    """Medir soft y pilotos en la primaria observada y conservar el CFI original."""
    out = make_buoy.downlink(text)
    out = once(out, fragment('focal_types_fw.inc'), fragment('prism_types_fw.inc'))
    focal_phy = fragment('focal_phy_fw.inc')
    out = once(out, focal_phy, focal_phy + '\n' + fragment('prism_phy_fw.inc'))
    old = '''        const bool ok = observed && focal_grid(sf, bcfi, best, *metric_out, e, scores);
        focal_step(FOCAL_SYMBOL, FOCAL_GRID, ok);'''
    new = '''        const bool focal_ok = observed && focal_grid(sf, bcfi, best, *metric_out, e, scores);
        uint8_t c_code = 0, d_code = 0;
        const bool metrics_ok = observed && sf == 5 && FOUR_PORTS &&
            prism_metrics(soft, ks, hp0, hp1, g_h2, g_h3, &c_code, &d_code);
        focal_attempt.metrics_ready = metrics_ok;
        if (metrics_ok) { focal_attempt.c_code = c_code; focal_attempt.d_code = d_code; }
        focal_step(FOCAL_SYMBOL, FOCAL_GRID, focal_ok && metrics_ok);'''
    return once(out, old, new)


def stage(args):
    """Validar entradas y destinos; escribir solo los dos destinos solicitados."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para PRISM')
    headers = [src.parent / make_buoy.HEADER_DIR / name for name in make_buoy.HEADERS]
    all_paths = paths + headers
    present = [path for path in all_paths if path.exists()]
    if (len(set(all_paths)) != len(all_paths) or
            any(a.samefile(b) for a, b in combinations(present, 2))):
        raise ValueError('Ruta compartida con una cabecera de entrada')
    for header in headers:
        checked(header.read_bytes(), make_buoy.HEADERS[header.name], header.name)
    app_bytes = checked(encoded(app(source(src, DUAL_SHA256))), PRISM_SHA256, 'PRISM app_main.c')
    dl_bytes = checked(encoded(downlink(source(dl, DUAL_DL_SHA256))), PRISM_DL_SHA256, 'PRISM dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
