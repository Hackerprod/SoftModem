# SPDX-License-Identifier: AGPL-3.0-or-later
"""Anadir una variante de mezcla piloto a una fuente PRISM ya cerrada."""
from make_gap import once
from make_solo import fragment


def downlink(text):
    """Instrumentar una ruta SI y aplicar B solo despues de medir s7."""
    anchor = 'static bool gain_epoch(struct gain_state *s, struct gain_row *row,'
    body = fragment('seven_phy_types.inc') + '\n' + fragment('seven_phy_fw.inc') + '\n\n' + anchor
    text = once(text, anchor, body)

    anchor = 'static __attribute__((noinline)) bool quality_pilots(struct quality_row *q,'
    declaration = ('static bool seven_mix_s7(cplxf (*filtered)[NCRS], '
                   'const struct quality_row *q, const cplxf *grid, '
                   'const cplxf *ref, const int *k);\n\n')
    text = once(text, anchor, declaration + anchor)
    text = once(text, 'const cplxf (*filtered)[NCRS]', 'cplxf (*filtered)[NCRS]')
    anchor = '    q->angle = (int)lroundf(1000.0f * angle);\n    return true;'
    replacement = ('    q->angle = (int)lroundf(1000.0f * angle);\n'
                   '    if (filtered && !seven_mix_s7(filtered, q, grid, ref, k)) return false;\n'
                   '    return true;')
    text = once(text, anchor, replacement)

    anchor = '    struct gap_block *gap = control ? control->gap : NULL;\n'
    hook = '\n'.join((
        '    if (seven_state.active && subframe == 5) {',
        '        if (++seven_state.calls != 1) seven_state.bad = true;',
        '    }',
        ''))
    text = once(text, anchor, anchor + hook)

    anchor = '    struct gain_row *gain = late ? gain_current() : NULL;\n'
    hook = ('    if (seven_state.active && subframe == 5 && (!late || !counts || !gain))\n'
            '        seven_state.bad = true;\n')
    text = once(text, anchor, anchor + hook)

    anchor = '\n'.join((
        '        if (!smooth_prepare(table, control, quality, smt)) {',
        '            batch_erase(table, table_bytes);',
        '            pusch_arena_rewind(mk);',
        '            return -EDOM;',
        '        }',
        ''))
    hook = '\n'.join((
        '        if (seven_state.active && subframe == 5) {',
        '            if (++seven_state.assigned != 1 || !seven_seed(table, quality))',
        '                seven_state.bad = true;',
        '        }',
        ''))
    text = once(text, anchor, anchor + hook)

    anchor = '\n'.join((
        '        if (late && (l == 4 || l == 8)) {',
        '            if (!epoch_refresh(work, table, quality, late, grid, l)) goto demap_done;',
        ''))
    hook = '\n'.join((
        '        if (seven_state.active && subframe == 5 && l == 8) {',
        '            if (seven_state.sealed) seven_state.bad = true;',
        '            seven_state.sealed = true;',
        '        }',
        anchor.rstrip('\n'),
        '            if (l == 8 && seven_state.active && !seven_refresh_x(table, quality))',
        '                goto demap_done;',
        ''))
    text = once(text, anchor, hook)

    anchor = 'float llr = -active[bi] * s * 20.0f;'
    hook = '\n'.join((
        '                if (seven_state.active && subframe == 5 && l <= 7) {',
        '                    seven_hash_float(bits[bi]);',
        '                    seven_hash_float(active[bi]);',
        '                    seven_hash_float(weight);',
        '                    seven_state.components++;',
        '                }',
        '                ' + anchor))
    text = once(text, anchor, hook)
    return text
