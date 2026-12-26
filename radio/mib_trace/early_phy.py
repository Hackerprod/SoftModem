# SPDX-License-Identifier: AGPL-3.0-or-later
"""Anadir la medicion EARLY al downlink PRISM aprobado."""
from hashlib import sha256

from make_solo import fragment


PRISM_DL_SHA256 = '6f2c632d1f6e345a9e89ab98476707a84e974e2699df82cd397d35f6e17c189b'


def once(text, old, new, name):
    """Aplicar una sustitucion unica y acotada."""
    if text.count(old) != 1:
        raise ValueError('Ancla EARLY distinta: ' + name)
    return text.replace(old, new, 1)


def transform(text):
    """Agregar EARLY a la fuente PRISM cuya identidad se fija antes del cambio."""
    normalized = text.replace('\r\n', '\n') if isinstance(text, str) else ''
    if sha256(normalized.encode('utf8')).hexdigest() != PRISM_DL_SHA256:
        raise ValueError('La entrada no es el dl_rar.c PRISM aprobado')
    out = once(normalized, '#include "lte_phy_internal.h"\n',
               '#include "lte_phy_internal.h"\n' + fragment('early_phy_types.inc'), 'API')
    old_work = '''struct epoch_work {
    cplxf ref[NCRS];
    int k[NCRS];
    float buf[2 * (MAXPRB - NCRS / 2 + NCRS)];
};'''
    new_work = '''struct epoch_work {
    cplxf ref[NCRS];
    union {
        struct { int k[NCRS]; float buf[2 * (MAXPRB - NCRS / 2 + NCRS)]; };
        struct {
            cplxf samples[2][NCRS];
        };
    };
};'''
    out = once(out, old_work, new_work, 'reserva epoch')
    mark = '''struct epoch_tail {
    struct quality_moments a, b;
    int first;
};'''
    out = once(out, mark, mark + '\n\n' + fragment('early_phy_fw.inc'), 'PHY EARLY')
    out = once(out, '    struct quality_moments slots_b[2] = {0};',
               '    struct quality_moments slots_b[2] = {0};\n'
               '    struct quality_moments early_de = {0}, early_dm = {0};\n'
               '    const bool early_active = early_is_active();\n'
               '    const bool early_treated = early_is_treated();', 'estado local')
    old_prepare = '''        if (!smooth_prepare(table, control, quality, smt)) {
            batch_erase(table, table_bytes);
            pusch_arena_rewind(mk);
            return -EDOM;
        }
    }
	int outlen = 3*(K+4);'''
    new_prepare = '''        if (!smooth_prepare(table, control, quality, smt)) {
            batch_erase(table, table_bytes);
            pusch_arena_rewind(mk);
            return -EDOM;
        }
        if (early_active && (!gain ||
            !early_prepare(words, n, start, control, quality, table, work, td))) {
            early_current.fault = true;
            batch_erase(table, table_bytes);
            if (work) batch_erase(work, work_bytes);
            pusch_arena_rewind(mk);
            return -EDOM;
        }
    }
	int outlen = 3*(K+4);'''
    out = once(out, old_prepare, new_prepare, 'preparacion s4')
    old_loop = '''        if (late && (l == 4 || l == 8)) {
            if (!epoch_refresh(work, table, quality, late, grid, l)) goto demap_done;
        } else if (late && l == 11) {'''
    new_loop = '''        if (early_active && l == 4 && !early_confirm(work, quality, table, grid))
            goto demap_done;
        if (late && (l == 4 || l == 8)) {
            if (!epoch_refresh(work, table, quality, late, grid, l)) goto demap_done;
        } else if (late && l == 11) {'''
    out = once(out, old_loop, new_loop, 'confirmacion s4')
    old_pair = '''                    smooth_soft(&p->a, r0, r1, bits);
                    smooth_soft(&p->b, r0, r1, bits_b);
                    if (choose_b) active = bits_b;'''
    new_pair = '''                    smooth_soft(&p->a, r0, r1, bits);
                    struct smooth_pair local_b;
                    const struct smooth_pair *early_pair = &p->b;
                    if (early_active && early_treated && l <= 3) {
                        cplxf d0, d1;
                        if (!early_delta(work, quality, pair & 1, first, &d0) ||
                            !early_delta(work, quality, pair & 1, kabs, &d1)) goto demap_done;
                        local_b = p->b;
                        cplxf original_x = local_b.x;
                        float ratio = (float)(offset[l] - offset[0]) /
                                      (float)(offset[4] - offset[0]);
                        local_b.x += (d0 + d1) * ratio;
                        if (crealf(local_b.x) != crealf(original_x) ||
                            cimagf(local_b.x) != cimagf(original_x))
                            early_current.changed = true;
                        if (!smooth_gain(&local_b)) goto demap_done;
                        early_pair = &local_b;
                    }
                    smooth_soft(early_pair, r0, r1, bits_b);
                    if (choose_b) active = bits_b;'''
    out = once(out, old_pair, new_pair, 'copia local')
    weight_anchor = '''                    if (gain) {
                        weight = gain_power(&p->b) / gs.mean;
                        if (!quality_finite(weight) || weight < 0.0f) goto demap_done;
                        gs.seen++;
                        if (in_tail) gain_tail(&gs, gain, p->b.gain, weight, bits_b);
                    }
                } else if (FOUR_PORTS)'''
    weight_hook = weight_anchor.replace('                } else if (FOUR_PORTS)',
        '''                    if (early_active && l >= 4 &&
                        !early_digest_pair(p, r0, r1, weight, bits_b)) goto demap_done;
                } else if (FOUR_PORTS)''')
    out = once(out, weight_anchor, weight_hook, 'digest tras peso')
    old_count = '''                if (smt) {
                    struct quality_moments *m = &slots_b[l >= 7];
                    float x = bits_b[bi];
                    m->sum_abs += fabsf(x);
                    m->sum_sq += x * x;
                    m->n++;
                }'''
    new_count = '''                if (smt) {
                    struct quality_moments *m = &slots_b[l >= 7];
                    float x = bits_b[bi];
                    m->sum_abs += fabsf(x);
                    m->sum_sq += x * x;
                    m->n++;
                    if (early_active && l <= 3) early_add(&early_de, x);
                    if (early_active && l >= 4 && l <= 6) early_add(&early_dm, x);
                }'''
    out = once(out, old_count, new_count, 'dispersion')
    out = once(out, 'demap_done:;\n    if (smt) {',
               'demap_done:\n    if (early_active) early_finish_metrics(&early_de, &early_dm, subframe, quality);\n    if (smt) {',
               'cierre metricas')
    return out if out.endswith('\n') else out + '\n'
