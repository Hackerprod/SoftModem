# SPDX-License-Identifier: AGPL-3.0-or-later
"""Crear EARLY sobre las salidas verificadas de SEVEN y PRISM."""
from itertools import combinations
from pathlib import Path
import sys

import make_buoy
import make_prism
import make_seven
from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_gap import once
from make_solo import fragment
from make_twin import section
import early_phy

SEVEN_APP_SHA256 = make_seven.SEVEN_APP_SHA256
EARLY_APP_SHA256 = 'dc44e6e15dc73d05e331a8973bf61f328560263e7303d582a516d9a3006e376f'
EARLY_DL_SHA256 = 'dd8868eb20a94ecad547350768414f7c1432b66ba6dc31622cbc02430d9b35f8'


def app(text):
    """Sustituir el testigo SEVEN por EARLY y preservar calendario y control."""
    out = make_seven.app(text)
    checked(encoded(out), SEVEN_APP_SHA256, 'SEVEN app_main.c intermedio')
    out = once(out, fragment('seven_phy_types.inc'), fragment('early_phy_types.inc'))
    out = once(out, fragment('seven_app_memory.inc'), fragment('early_app_memory.inc'))
    out = once(out, '    memset(seven_state_bits, 0, sizeof seven_state_bits);\n'
                   '    prism_begin();',
               '    early_memory_begin();\n    prism_begin();')

    # Mantener ambos inicios de SEVEN y abrir EARLY con la misma identidad.
    out = out.replace('seven_open(', 'early_open(')
    out = out.replace('struct seven_witness', 'struct early_witness')
    out = out.replace('seven_close(', 'early_close(')
    out = out.replace('seven_state_set(', 'early_state_set(')
    out = out.replace('seven_state_get(', 'early_state_get(')

    # Las dos capturas se cotejan antes de convertir la copia local en EARLY.
    open_old = '''        const bool witness_ok = !assigned ? trial->witness.status == 0 :
            treated ? trial->witness.status == 2 || trial->witness.status == 3 :
                      trial->witness.status == 1;'''
    open_new = '''        const bool witness_ok = !assigned ? trial->witness.status == 0 :
            treated ? trial->witness.status == 2 || trial->witness.status == 3 :
                      trial->witness.status == 1;
        if (assigned && (trial->witness.de > 10000 || trial->witness.dm > 10000 ||
                         trial->witness.i04 > 10000)) {
            trial->code = TWIN_FAULT;
            anchor_run->transport_error = 1;
        }'''
    out = once(out, open_old, open_new)

    # Exigir igualdad de Dm e I04 y cotejar F1 de ambas rutas antes de reutilizar B.
    pair_old = '''    coast_compare(&out, full,
                  &arms_local[0], &arms_local[1]);
    if (arms_local[0].witness.digest != arms_local[1].witness.digest ||
        arms_local[0].witness.components != arms_local[1].witness.components ||'''
    pair_new = '''    coast_compare(&out, full,
                  &arms_local[0], &arms_local[1]);
    if (arms_local[0].witness.digest != arms_local[1].witness.digest ||
        arms_local[0].witness.components != arms_local[1].witness.components ||'''
    out = once(out, pair_old, pair_new)

    # Para cambios efectivos se mantienen T01, T23, T11, D1, D11, Dm e I04.
    old_equal = section(out, 'static bool coast_seven_equal(',
                        '\n/* El CRC pertenece al bloque comparado.')
    new_equal = '''static bool coast_early_equal(const struct coast_trial *a, const struct coast_trial *b,
                              bool full)
{
    if (full) return coast_identical(a, b);
    const struct twin_primary *x = &a->p, *y = &b->p;
    const struct coast_fields *u = &a->f, *v = &b->f;
    struct late_row lx = u->late, ly = v->late;
    return x->rc == y->rc && x->k == y->k && x->rv == y->rv &&
           x->origin == y->origin && x->five == y->five && x->six == y->six &&
           probe_same(&x->vote, &y->vote) && probe_same(&x->raw, &y->raw) &&
           a->witness.digest == b->witness.digest &&
           a->witness.components == b->witness.components &&
           a->witness.dm == b->witness.dm && a->witness.i04 == b->witness.i04 &&
           u->phase.grant == v->phase.grant && u->phase.rv == v->phase.rv &&
           u->phase.veto == v->phase.veto && u->phase.phase == v->phase.phase &&
           u->join.trust == v->join.trust && u->join.mix == v->join.mix &&
           u->join.used == v->join.used &&
           u->quality.rb == v->quality.rb && u->quality.nr == v->quality.nr &&
           u->quality.cfi == v->quality.cfi && u->quality.k == v->quality.k &&
           u->smooth.t01 == v->smooth.t01 && u->smooth.d1 == v->smooth.d1 &&
           u->gain.initial == v->gain.initial &&
           lx.t23b == ly.t23b &&
           (u->gain.flags & (GAIN_PLAN | GAIN_PRESENT | GAIN_APPLIED)) ==
           (v->gain.flags & (GAIN_PLAN | GAIN_PRESENT | GAIN_APPLIED)) &&
           !memcmp(&lx, &ly, sizeof lx) && !memcmp(&u->epoch, &v->epoch, sizeof u->epoch);
}
'''
    out = once(out, old_equal, new_equal)
    out = out.replace('!coast_seven_equal(a, b, identical)',
                      '!coast_early_equal(a, b, identical)')

    # Con identidad o sin cambio se coteja tambien De, D0 y el bloque completo.
    coast_identical = section(out, 'static bool coast_identical(',
                              '\n/* Bajo tratamiento efectivo')
    coast_identical = coast_identical.replace('a->witness.components == b->witness.components &&',
        'a->witness.components == b->witness.components &&\n'
        '           a->witness.de == b->witness.de && a->witness.dm == b->witness.dm &&\n'
        '           a->witness.i04 == b->witness.i04 &&')
    out = once(out, section(out, 'static bool coast_identical(',
                            '\n/* Bajo tratamiento efectivo'), coast_identical)

    # Cotejar las rutas originales antes de guardar las cuatro medidas en B.
    out = once(out, '/* Revisar ambas rutas incluso cuando falta una asignacion de SI. */',
        '''/* Validar los seis bytes reutilizados despues del cotejo en coast_pair. */
static bool early_measure_valid(const uint8_t value[PRISM_MEASURE_BYTES],
                                unsigned status, bool grant)
{
    if (!value || status > 3) return false;
    const uint64_t raw = prism_load48(value);
    if (!grant) return status == 0 && raw == UINT64_C(0xffffffffffff);
    if (status < 1 || raw >> 48) return false;
    for (unsigned k = 0; k < 4; k++)
        if (((raw >> (12U * k)) & 0xfffU) > 4094U) return false;
    return true;
}

/* Revisar ambas rutas incluso cuando falta una asignacion de SI. */''')

    out = once(out, '/* El CRC pertenece al bloque comparado.',
        '''/* Cotejar las medidas PRISM originales antes de reutilizar los seis bytes B. */
static bool early_pair_pack(int t, const struct coast_trial *a,
                            const struct coast_trial *b)
{
    if ((unsigned)t >= TWIN_SLOTS || !a || !b ||
        a->f.phase.grant != b->f.phase.grant) return false;
    uint8_t *left = prism_slot(t, 0), *right = prism_slot(t, 1);
    if (!left || !right || memcmp(left, right, PRISM_MEASURE_BYTES)) return false;
    uint64_t packed = UINT64_C(0xffffffffffff);
    if (a->f.phase.grant) {
        if (!prism_valid(left, a->f.quality.cfi) ||
            !prism_valid(right, b->f.quality.cfi) ||
            a->witness.de > 10000 || b->witness.de > 10000 ||
            a->witness.dm > 10000 || a->witness.i04 > 10000 ||
            a->witness.dm != b->witness.dm || a->witness.i04 != b->witness.i04)
            return false;
        packed = 0;
        const uint16_t values[4] = {a->witness.de, b->witness.de,
                                    a->witness.dm, a->witness.i04};
        for (unsigned k = 0; k < 4; k++)
            packed |= (uint64_t)((4094U * values[k] + 5000U) / 10000U) << (12U * k);
    } else if (early_state_get((unsigned)t) != 0) return false;
    prism_store48(right, packed);
    return true;
}

/* El CRC pertenece al bloque comparado.''')

    out = once(out,
        '    coast_compare(&out, full,\n                  &arms_local[0], &arms_local[1]);',
        '    coast_compare(&out, full,\n                  &arms_local[0], &arms_local[1]);\n'
        '    if (!early_pair_pack(i - ANCHOR_CAL, &arms_local[0], &arms_local[1]))\n'
        '        out.flags |= COAST_ERROR;')

    # Validar las medidas obligatorias incluso cuando De y D0 pueden divergir.
    out = once(out,
        '''    if (full &&
        (a != b || r->mask_a != r->mask_b ||
        r->clip_a != r->clip_b || r->k != q->k || r->rb != q->rb || r->nr != q->nr ||
        r->cfi != q->cfi || r->t01 != m->t01 || r->t23 != l->t23b ||
        r->t11 != l->t11b || r->d0 != m->d0 || r->d1 != m->d1 ||
        r->d11 != l->d11b)) return false;''',
        '''    if (full &&
        (a != b || r->mask_a != r->mask_b ||
        r->clip_a != r->clip_b || r->k != q->k || r->rb != q->rb || r->nr != q->nr ||
        r->cfi != q->cfi || r->t01 != m->t01 || r->t23 != l->t23b ||
        r->t11 != l->t11b || r->d0 != m->d0 || r->d1 != m->d1 ||
        r->d11 != l->d11b)) return false;
    if (!full && (r->k != q->k || r->rb != q->rb || r->nr != q->nr ||
        r->cfi != q->cfi || r->t01 != m->t01 || r->t23 != l->t23b ||
        r->t11 != l->t11b || r->d1 != m->d1 || r->d11 != l->d11b)) return false;
    /* early_measure_valid se aplica a F1 despues de cotejar y reutilizar B. */''')

    # Las versiones distinguen el contrato EARLY de C1 y F1 sin alterar Y1.
    out = once(out, 'packet[0] = round ? 132 : 4;',
               'packet[0] = round ? 133 : 5;')
    out = once(out, 'uint8_t packet[PRISM_F1_BYTES] = {round ? 134 : 6,',
               'uint8_t packet[PRISM_F1_BYTES] = {round ? 135 : 7,')

    # F1 izquierda conserva PRISM; derecha contiene el bloque de cuatro medidas.
    out = once(out, '!prism_valid(x, a) || !prism_valid(y, b)',
               '!prism_valid(x, a) || !early_measure_valid(y, early_state_get((unsigned)t), ph->grant)')
    out = once(out, '    return !memcmp(x, y, PRISM_MEASURE_BYTES);',
               '    return true;')

    # Limpiar el banco de estados tras finalizar ambas rondas F1.
    out = once(out, '    discard(seven_state_bits, sizeof seven_state_bits);',
               '    discard(early_state_bits, sizeof early_state_bits);')

    # Separar cada banco PROBE por el tiempo de su salida UART real.
    probe_old = section(out, 'static void probe_report(',
                        '\n\n/* Only diagnostics leave RAM.')
    probe_new = '''static void probe_report(const struct probe_run *run)
{
    for (int k = 0; k < 2; k++) {
        const struct probe_bank *b = &run->bank[k];
        unsigned row_bytes = 0;
        for (int j = 0; j < 2; j++) {
            const struct probe_phase *r = &b->phase[j];
            const int written = printf("PROBE i=%d sf=%d phase=%d step=%llu ok=%d hit=%d peak=%d lag=%d "
                   "dt=%" PRId32 " n=%d alt=%d sss=%d second=%d same=%d half=%d "
                   "norm=%d strong=%d err=%d ticks=%u\\n",
                   k, b->sf, j * PROBE_HALF, (unsigned long long)b->step, b->ok,
                   r->hit, r->peak, r->lag, b->dt, r->n, r->alt, r->sss, r->second,
                   r->same, r->half, r->norm, r->strong, r->err, run->ticks);
            row_bytes += written < 0 ? 240U : (unsigned)written + 1U;
        }
        /* printf cuenta LF; sumar CR y fase de tick para UART 8N1. */
        const unsigned ticks = 1U +
            (row_bytes * 10U * configTICK_RATE_HZ +
             CONFIG_ESP_CONSOLE_UART_BAUDRATE - 1U) / CONFIG_ESP_CONSOLE_UART_BAUDRATE;
        vTaskDelay(ticks);
    }
}'''
    out = once(out, probe_old, probe_new)
    return out


def downlink(text):
    """Aplicar EARLY sobre el downlink PRISM verificado."""
    prism_text = make_prism.downlink(text)
    checked(encoded(prism_text), make_prism.PRISM_DL_SHA256, 'PRISM dl_rar.c intermedio')
    return early_phy.transform(prism_text)


def stage(args):
    """Validar las cuatro rutas y cabeceras antes de escribir dos destinos."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para EARLY')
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
    app_bytes = checked(encoded(app(source(src, DUAL_SHA256))), EARLY_APP_SHA256,
                        'EARLY app_main.c')
    dl_bytes = checked(encoded(downlink(source(dl, DUAL_DL_SHA256))), EARLY_DL_SHA256,
                       'EARLY dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
