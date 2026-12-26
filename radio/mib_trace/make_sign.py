# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara SIGN a partir de LATE sin alterar la adquisicion ni el seguimiento."""
from pathlib import Path
import sys

from make_gap import once
import late_phy
import make_anchor
import make_late
import make_pairsib
import make_phase
import make_quality
import make_smooth
import sign_phy


ASSIGNMENT = r"""/* Cada grupo cruza las dos ramas y ambas paridades en cuatro parejas. */
static uint16_t sign_assignment(int i)
{
    static const uint8_t abba[] = {0, 1, 1, 0};
    const unsigned pair = (i - ANCHOR_CAL) / 2;
    const unsigned g = pair / 4, k = pair % 4;
    const unsigned b = abba[k] ^ join_inverse;
    const unsigned parity = (k >> 1) ^ (g & 1U) ^ (phase_mode - 2);
    return b | (parity << 2);
}

"""


SCHEDULE = r"""        /* Programar antes de los posibles saltos y nunca prestar filas al calibrar. */
        const bool post_cal = i >= ANCHOR_CAL;
        if (anchor_run) anchor_run->smooth[i].b = post_cal;
        const bool measure = anchor_run && late_rows && post_cal;
        struct late_row *late_slot = measure ? &late_rows[i] : NULL;
        struct sign_counts *sign_slot = measure ? &anchor_run->sign[i] : NULL;
        const uint16_t late_assignment = measure ? sign_assignment(i) : 0;
        if (measure) late_slot->flags = late_assignment;"""


CHECKS = r"""
/* Ambas reservas comparten los limites y el borrado de los buffers originales. */
_Static_assert(PHASE_CAPACITY == 96 && sizeof(struct sign_counts) == 5 * sizeof(uint16_t),
               "Unexpected SIGN layout");
_Static_assert(_Alignof(float) % _Alignof(struct anchor_sweep) == 0 &&
               _Alignof(float) % _Alignof(int16_t) == 0, "SIGN scratch alignment");
"""


def _late_report():
    """Reconstruye exactamente los seis informes sustituidos sin tocar los controles."""
    cleanup = '        discard(anchor_run, QUALITY_BYTES);'
    anchor = once(make_anchor.REPORT, cleanup, make_smooth.REPORT + make_late.REPORT + cleanup)
    quality = once(make_quality.REPORT,
                   '        discard(quality_rows, QUALITY_BYTES);\n        quality_rows = NULL;',
                   anchor)
    cleanup = '    discard(phase_rows, phase_count * sizeof *phase_rows);'
    return once(make_phase.REPORT, cleanup, make_pairsib.REPORT + quality + cleanup)


def sign(text):
    """Presta las dos filas juntas y conserva la posicion de cada hueco."""
    staged = make_late.late(text)
    staged = once(staged, late_phy.DECL, '')
    marker = 'static struct anchor_sweep {'
    staged = once(staged, marker, sign_phy.DECL + '\n' + marker +
                  '\n    struct sign_counts sign[PHASE_CAPACITY];')
    storage = once(make_late.STORAGE, '== 9 * sizeof(uint16_t)', '== 10 * sizeof(uint16_t)')
    staged = once(staged, make_late.STORAGE, storage + CHECKS)
    old = once(make_smooth.CROSSOVER, 'static int smooth_arm(', 'static int late_arm(')
    staged = once(staged, old, ASSIGNMENT)
    staged = once(staged, make_late.SCHEDULE, SCHEDULE)
    inspect = '        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz);'
    staged = once(staged, '        late_current = late_slot;\n' + inspect +
                  '\n        late_current = NULL;',
                  '        late_current = late_slot;\n        sign_current = sign_slot;\n' +
                  inspect + '\n        sign_current = NULL;\n        late_current = NULL;')
    staged = once(staged, '''            if (late_slot && !row->grant)
                *late_slot = (struct late_row){.flags = late_assignment};''',
                  '''            if (measure && !row->grant) {
                *late_slot = (struct late_row){.flags = late_assignment};
                *sign_slot = (struct sign_counts){0};
            }''')
    wire = Path(__file__).with_name('sign_wire.inc').read_text(encoding='ascii')
    marker = '/* Retain the existing aggregate schema across both arms. */'
    staged = once(staged, marker, wire + '\n\n' + marker)
    return once(staged, _late_report(), '    sign_report();\n')


def downlink(text):
    """Mantiene la misma base LATE en ambos archivos generados."""
    return sign_phy.transform(make_late.downlink(text))


def stage(args):
    """Valida ambas transformaciones y su interfaz antes de escribir los destinos."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = sign(src.read_text(encoding='utf8'))
    dl_text = downlink(dl.read_text(encoding='utf8'))
    if any(t.count(sign_phy.DECL) != 1 or late_phy.DECL in t for t in (main_text, dl_text)):
        raise ValueError('Expected a single shared SIGN interface')
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(sys.argv[1:])
