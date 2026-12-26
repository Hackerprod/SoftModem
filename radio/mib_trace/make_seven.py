# SPDX-License-Identifier: AGPL-3.0-or-later
"""Crear SEVEN sobre PRISM con dos rutas W de igual inicio."""
from itertools import combinations
from pathlib import Path
import sys

import make_prism
import make_buoy
from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_gap import once
from make_solo import fragment
from make_twin import section
import seven_phy

PRISM_SHA256 = make_prism.PRISM_SHA256
PRISM_DL_SHA256 = make_prism.PRISM_DL_SHA256
SEVEN_APP_SHA256 = 'db2afc9bb3267446495ebb8326992ff5c64852be0170149f1b40cb094d75799a'
SEVEN_DL_SHA256 = 'a73e2c5c173d283b832ca76847613aedbba7d3c3227f03b0c6ebf0633de49b0f'


def app(text):
    """Construir la comparacion W/W y guardar el testigo efimero de s7."""
    out = make_prism.app(text)
    checked(encoded(out), PRISM_SHA256, 'PRISM app_main.c intermedio')
    out = once(out, fragment('prism_types_fw.inc'),
               fragment('prism_types_fw.inc') + '\n' + fragment('seven_phy_types.inc'))
    out = once(out, fragment('prism_memory_fw.inc'),
               fragment('prism_memory_fw.inc') + '\n' + fragment('seven_app_memory.inc'))
    out = once(out, '    prism_begin();',
               '    memset(seven_state_bits, 0, sizeof seven_state_bits);\n'
               '    prism_begin();')

    # Los dos brazos usan el mismo inicio historico; ph.cp y ph.lock conservan su origen.
    out = once(out, 'const int start = shadow ? out.start : cp;',
               'const int start = out.start;')
    out = once(out, '(shadow && !starts)', '!starts')

    # El cambio de piloto solo cubre el simbolo s7. Las identidades quedan emparejadas.
    begin = '''        coast_run(s, words, i, start, cfo, valid_slot, shadow, history, trial);'''
    wrapped = '''        const int j = (i - ANCHOR_CAL) / 2;
        const bool selected_identity = j % 6 == 0 && ((j >= 24) ^ join_inverse);
        const bool treated = selected_identity || (shadow && j % 6 != 0);
        seven_open(treated);
        coast_run(s, words, i, start, cfo, valid_slot, shadow, history, trial);
        const bool assigned = trial->f.phase.grant;
        const bool closed = seven_close(&trial->witness, assigned);
        const bool witness_ok = !assigned ? trial->witness.status == 0 :
            treated ? trial->witness.status == 2 || trial->witness.status == 3 :
                      trial->witness.status == 1;
        if (!closed || !witness_ok) {
            trial->code = TWIN_FAULT;
            anchor_run->transport_error = 1;
        }
        if (shadow && i >= ANCHOR_CAL && i < PHASE_CAPACITY)
            seven_state_set((unsigned)(i - ANCHOR_CAL), trial->witness.status);'''
    out = once(out, begin, wrapped)

    # Los fallos previos a coast_run no pueden dejar un testigo residual.
    out = once(out, 'struct coast_trial {\n    struct twin_primary p;',
               'struct coast_trial {\n    struct seven_witness witness;\n    struct twin_primary p;')

    # Incluir el testigo en la igualdad de rutas cuando no hubo cambio efectivo.
    equal_old = '''           u->phase.grant == v->phase.grant && u->phase.rv == v->phase.rv &&'''
    equal_new = '''           a->witness.components == b->witness.components &&
           a->witness.digest == b->witness.digest &&
           u->phase.grant == v->phase.grant && u->phase.rv == v->phase.rv &&'''
    out = once(out, equal_old, equal_new)

    old_equal = section(out, 'static bool coast_identical(',
                        '\n/* El CRC pertenece al bloque comparado.')
    new_equal = '''static bool coast_identical(const struct coast_trial *a, const struct coast_trial *b)
{
    const struct twin_primary *x = &a->p, *y = &b->p;
    const struct coast_fields *u = &a->f, *v = &b->f;
    return a->code == b->code && x->rc == y->rc && x->len == y->len &&
           x->k == y->k && x->rv == y->rv && x->iteration == y->iteration &&
           x->origin == y->origin && x->prefix == y->prefix && x->paired == y->paired &&
           x->equal == y->equal && x->five == y->five && x->six == y->six &&
           probe_same(&x->vote, &y->vote) && probe_same(&x->raw, &y->raw) &&
           a->witness.digest == b->witness.digest &&
           a->witness.components == b->witness.components &&
           u->phase.grant == v->phase.grant && u->phase.rv == v->phase.rv &&
           u->phase.crc == v->phase.crc && u->phase.uper == v->phase.uper &&
           u->phase.veto == v->phase.veto && u->phase.phase == v->phase.phase &&
           !memcmp(&u->join, &v->join, sizeof u->join) &&
           !memcmp(&u->quality, &v->quality, sizeof u->quality) &&
           !memcmp(&u->smooth, &v->smooth, sizeof u->smooth) &&
           !memcmp(&u->gain, &v->gain, sizeof u->gain) &&
           !memcmp(&u->late, &v->late, sizeof u->late) &&
           !memcmp(&u->epoch, &v->epoch, sizeof u->epoch);
}

/* Bajo tratamiento efectivo solo se omiten las salidas que pueden divergir. */
static bool coast_seven_equal(const struct coast_trial *a, const struct coast_trial *b,
                              bool full)
{
    if (full) return coast_identical(a, b);
    const struct twin_primary *x = &a->p, *y = &b->p;
    const struct coast_fields *u = &a->f, *v = &b->f;
    struct late_row lx = u->late, ly = v->late;
    lx.t11a = ly.t11a = lx.t11b = ly.t11b = 0;
    lx.d11a = ly.d11a = lx.d11b = ly.d11b = 0;
    return x->rc == y->rc && x->k == y->k && x->rv == y->rv &&
           x->origin == y->origin && x->five == y->five && x->six == y->six &&
           probe_same(&x->vote, &y->vote) && probe_same(&x->raw, &y->raw) &&
           a->witness.digest == b->witness.digest &&
           a->witness.components == b->witness.components &&
           u->phase.grant == v->phase.grant && u->phase.rv == v->phase.rv &&
           u->phase.veto == v->phase.veto && u->phase.phase == v->phase.phase &&
           u->join.trust == v->join.trust && u->join.mix == v->join.mix &&
           u->join.used == v->join.used &&
           u->quality.rb == v->quality.rb && u->quality.nr == v->quality.nr &&
           u->quality.cfi == v->quality.cfi && u->quality.k == v->quality.k &&
           u->smooth.d0 == v->smooth.d0 && u->smooth.t01 == v->smooth.t01 &&
           u->gain.initial == v->gain.initial &&
           lx.t23b == ly.t23b &&
           (u->gain.flags & (GAIN_PLAN | GAIN_PRESENT | GAIN_APPLIED)) ==
           (v->gain.flags & (GAIN_PLAN | GAIN_PRESENT | GAIN_APPLIED)) &&
           !memcmp(&lx, &ly, sizeof lx) && !memcmp(&u->epoch, &v->epoch, sizeof u->epoch);
}
'''
    out = once(out, old_equal, new_equal)

    out = once(out,
        '(identical && !coast_identical(a, b))',
        '!coast_seven_equal(a, b, identical)')

    # Un cambio medido en B permite divergencia solo en los campos de la salida tratada.
    compare_old = '''    coast_compare(&out, cp == out.start, &arms_local[0], &arms_local[1]);'''
    compare_new = '''    const unsigned pair_j = (unsigned)(i - ANCHOR_CAL) / 2U;
    const bool identity = pair_j % 6U == 0;
    const bool full = identity || arms_local[1].witness.status != 3;
    coast_compare(&out, full,
                  &arms_local[0], &arms_local[1]);
    if (arms_local[0].witness.digest != arms_local[1].witness.digest ||
        arms_local[0].witness.components != arms_local[1].witness.components ||
        (identity && arms_local[0].witness.status != arms_local[1].witness.status) ||
        (!identity && arms_local[0].witness.status !=
                      (arms_local[0].f.phase.grant ? 1 : 0)) ||
        (!identity && arms_local[1].f.phase.grant && arms_local[1].witness.status < 2))
        out.flags |= COAST_ERROR;'''
    out = once(out, compare_old, compare_new)

    # Aceptar metricas divergentes solo si el testigo B confirma un cambio real.
    valid_old = '''    if (same && (a != b || r->mask_a != r->mask_b || r->clip_a != r->clip_b ||
        r->k != q->k || r->rb != q->rb || r->nr != q->nr || r->cfi != q->cfi ||
        r->t01 != m->t01 || r->t23 != l->t23b || r->t11 != l->t11b ||
        r->d0 != m->d0 || r->d1 != m->d1 || r->d11 != l->d11b)) return false;'''
    valid_new = '''    const unsigned pair_j = (unsigned)t / 2U;
    const bool treated = pair_j % 6U != 0 ||
                         ((pair_j >= 24U) ^ (unsigned)join_inverse);
    const unsigned witness = seven_state_get((unsigned)t);
    if (witness > 3 || (!ph->grant && witness) ||
        (ph->grant && (treated ? witness < 2 : witness != 1))) return false;
    const bool full = pair_j % 6U == 0 || witness != 3;
    const bool compare = (full && a) || both;
    if (full &&
        (a != b || r->mask_a != r->mask_b ||
        r->clip_a != r->clip_b || r->k != q->k || r->rb != q->rb || r->nr != q->nr ||
        r->cfi != q->cfi || r->t01 != m->t01 || r->t23 != l->t23b ||
        r->t11 != l->t11b || r->d0 != m->d0 || r->d1 != m->d1 ||
        r->d11 != l->d11b)) return false;'''
    out = once(out, valid_old, valid_new)
    out = once(out, 'const bool compare = (same && a) || both;', '')
    out = once(out, '    const bool same = start == r->start;\n', '')

    compare_old = '''    const bool both = ph->crc && b && b < TWIN_END;
\x20\x20\x20\x20
    if (!!(r->flags & COAST_COMPARE) != compare || !!(r->flags & COAST_SAME) != compare ||
        (both && r->k != q->k)) return false;
    const unsigned pair_j = (unsigned)t / 2U;
    const bool treated = pair_j % 6U != 0 ||
                         ((pair_j >= 24U) ^ (unsigned)join_inverse);
    const unsigned witness = seven_state_get((unsigned)t);
    if (witness > 3 || (!ph->grant && witness) ||
        (ph->grant && (treated ? witness < 2 : witness != 1))) return false;
    const bool full = pair_j % 6U == 0 || witness != 3;
    const bool compare = (full && a) || both;'''
    compare_new = '''    const unsigned pair_j = (unsigned)t / 2U;
    const bool treated = pair_j % 6U != 0 ||
                         ((pair_j >= 24U) ^ (unsigned)join_inverse);
    const unsigned witness = seven_state_get((unsigned)t);
    if (witness > 3 || (!ph->grant && witness) ||
        (ph->grant && (treated ? witness < 2 : witness != 1))) return false;
    const bool full = pair_j % 6U == 0 || witness != 3;
    const bool both = ph->crc && b && b < TWIN_END;
    const bool compare = (full && a) || both;
    if (!!(r->flags & COAST_COMPARE) != compare || !!(r->flags & COAST_SAME) != compare ||
        (both && r->k != q->k)) return false;'''
    out = once(out, compare_old, compare_new)

    pair_old = '''    const int start = (int)((8 * ph->offset + 62) / 125) + ph->cp;
    return start != row->start || !memcmp(x, y, PRISM_MEASURE_BYTES);'''
    pair_new = '''    return !memcmp(x, y, PRISM_MEASURE_BYTES);'''
    out = once(out, pair_old, pair_new)

    # Reutilizar byte 64: calibraciones historicas en C1 16..23 y testigos en 24..47.
    packet_old = '''    if (pair >= 16 && pair < 16 + ANCHOR_CAL) packet[64] = data->reserved[pair - 16];'''
    packet_new = '''    if (pair >= 16 && pair < 16 + ANCHOR_CAL) packet[64] = data->reserved[pair - 16];
    if (pair >= 24 && pair < C1_COUNT) {
        const unsigned first = (pair - 24) * 4;
        for (unsigned k = 0; k < 4; k++)
            packet[64] |= (uint8_t)(seven_state_get(first + k) << (2 * k));
    }'''
    out = once(out, packet_old, packet_new)
    out = once(out, 'packet[0] = round ? 131 : 3;',
               'packet[0] = round ? 132 : 4;')
    out = once(out, 'uint8_t packet[PRISM_F1_BYTES] = {round ? 133 : 5,',
               'uint8_t packet[PRISM_F1_BYTES] = {round ? 134 : 6,')

    # Limpiar el banco estatico antes de cada serie y despues de serializar F1.
    out = once(out, '    prism_report(links, count, errors);',
               '    prism_report(links, count, errors);\n'
               '    discard(seven_state_bits, sizeof seven_state_bits);')
    return out


def downlink(text):
    """Aplicar la extension PHY SEVEN sobre el downlink PRISM verificado."""
    prism_text = make_prism.downlink(text)
    checked(encoded(prism_text), PRISM_DL_SHA256, 'PRISM dl_rar.c')
    return seven_phy.downlink(prism_text)


def stage(args):
    """Validar entradas PRISM y escribir unicamente los dos destinos SEVEN."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para SEVEN')
    headers = [src.parent / make_buoy.HEADER_DIR / name for name in make_buoy.HEADERS]
    all_paths = paths + headers
    present = [path for path in all_paths if path.exists()]
    if (len(set(all_paths)) != len(all_paths) or
            any(a.samefile(b) for a, b in combinations(present, 2))):
        raise ValueError('Ruta compartida por entrada, destino o cabecera')
    for header in headers:
        if not header.is_file():
            raise ValueError('Falta la cabecera de adquisicion ' + header.name)
        checked(header.read_bytes(), make_buoy.HEADERS[header.name], header.name)
    app_bytes = checked(encoded(app(source(src, DUAL_SHA256))), SEVEN_APP_SHA256,
                        'SEVEN app_main.c')
    dl_bytes = checked(encoded(downlink(source(dl, DUAL_DL_SHA256))),
                       SEVEN_DL_SHA256, 'SEVEN dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
