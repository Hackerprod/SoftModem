# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara EPOCH y el estimador inicial en el receptor de difusion publica."""
from pathlib import Path
import sys

from make_gap import once
import epoch_phy
import late_phy
import make_late
import make_sign
import make_smooth
import make_smoothhold


CHECKS = r"""
/* LATE y ANCHOR ya verifican el espacio total disponible en g_x0 y g_x1. */
_Static_assert(PHASE_CAPACITY == @CAPACITY@ && sizeof(struct late_row) == 18 &&
               sizeof(struct epoch_counts) == 3, "Unexpected EPOCH layout");
_Static_assert(_Alignof(float) % _Alignof(struct anchor_sweep) == 0 &&
               _Alignof(float) % _Alignof(int16_t) == 0, "EPOCH scratch alignment");
"""


ASSIGNMENT = r"""/* Conservar la rama de LATE y alternar las reservas de s8 y s11 por pareja. */
static uint8_t epoch_assignment(int i)
{
    if (i < ANCHOR_CAL) return 0;
    const unsigned pair = (i - ANCHOR_CAL) / 2;
    const unsigned g = pair / 4, k = pair % 4;
    const unsigned parity = (k >> 1) ^ (g & 1U) ^ (phase_mode - 2);
    const unsigned parity11 = (k & 1U) ^ ((g >> 1) & 1U) ^ (phase_mode - 2);
    return (uint8_t)(late_arm(i) | (parity << 2) | (parity11 << 5));
}

"""


SCHEDULE = r"""        /* Programar antes de cualquier salto y excluir ambas filas al calibrar. */
        const bool post_cal = i >= ANCHOR_CAL;
        if (anchor_run) anchor_run->smooth[i].b = post_cal;
        const bool measure = anchor_run && late_rows && post_cal;
        struct late_row *late_slot = measure ? &late_rows[i] : NULL;
        struct epoch_counts *epoch_slot = measure ? &anchor_run->epoch[i] : NULL;
        const uint8_t late_assignment = measure ? epoch_assignment(i) : 0;
        if (measure) late_slot->flags = late_assignment;"""


FINISH = r"""            if (measure && !row->grant) {
                *late_slot = (struct late_row){.flags = late_assignment};
                *epoch_slot = (struct epoch_counts){0};
            } else if (measure) {
                /* Detectar una salida incompleta incluso si el PHY no llego a medir. */
                const unsigned expected = late_assignment | (1U << 4) | ((late_assignment & 1U) << 1);
                if (late_slot->flags != expected) late_slot->flags |= 1U << 3;
            }"""


def instrument(staged, hold=False):
    """Comparte las dos filas durante la inspeccion y conserva el calendario original."""
    capacity = 104 if hold else 96
    schedule = make_smoothhold.HOLD if hold else make_smooth.CROSSOVER
    arm = once(schedule, 'static int smooth_arm(', 'static int late_arm(')
    if staged.count(f'PHASE_CAPACITY = {capacity} }};') != 1:
        raise ValueError('Expected matching LATE capacity')
    staged = once(staged, late_phy.DECL, '')
    marker = 'static struct anchor_sweep {'
    staged = once(staged, marker, epoch_phy.DECL + '\n' + marker +
                  '\n    struct epoch_counts epoch[PHASE_CAPACITY];')
    checks = once(CHECKS, '@CAPACITY@', str(capacity))
    staged = once(staged, make_late.STORAGE, make_late.STORAGE + checks)
    staged = once(staged, arm, arm + ASSIGNMENT)
    staged = once(staged, make_late.SCHEDULE, SCHEDULE)
    inspect = '        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz);'
    staged = once(staged, '        late_current = late_slot;\n' + inspect +
                  '\n        late_current = NULL;',
                  '        late_current = late_slot;\n        epoch_current = epoch_slot;\n' +
                  inspect + '\n        epoch_current = NULL;\n        late_current = NULL;')
    staged = once(staged, '''            if (late_slot && !row->grant)
                *late_slot = (struct late_row){.flags = late_assignment};''', FINISH)
    wire = Path(__file__).with_name('epoch_wire.inc').read_text(encoding='ascii')
    marker = '/* Retain the existing aggregate schema across both arms. */'
    staged = once(staged, marker, wire + '\n\n' + marker)
    return once(staged, make_sign._late_report(), '    epoch_report();\n')


def epoch(source):
    """Mantiene ocho posiciones crudas y 44 parejas cruzadas ABBA o BAAB."""
    return instrument(make_late.late(source))


def downlink(source):
    """Usa el mismo procesamiento EPOCH en ambos calendarios."""
    return epoch_phy.transform(make_late.downlink(source))


def stage(generator, args):
    """Verifica los dos textos y la interfaz compartida antes de escribir los destinos."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = generator(src.read_text(encoding='utf8'))
    dl_text = downlink(dl.read_text(encoding='utf8'))
    if any(t.count(epoch_phy.DECL) != 1 or late_phy.DECL in t for t in (main_text, dl_text)):
        raise ValueError('Expected a single shared EPOCH interface')
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(epoch, sys.argv[1:])
