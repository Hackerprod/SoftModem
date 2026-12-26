# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara la actualizacion de pilotos sobre la misma base SMOOTH de REUSE."""
from pathlib import Path
import sys

from make_gap import once
import late_phy
import make_reuse
import make_smooth
import make_smoothhold


STORAGE = r"""
/* Tras los sondeos y el MIB, reservar solo el espacio que sigue a JOIN en g_x0. */
static struct late_row *late_rows;
enum {
    LATE_OFFSET = JOIN_VALUES * sizeof *join_soft,
    LATE_BYTES = PHASE_CAPACITY * sizeof(struct late_row)
};
_Static_assert(ANCHOR_CAL == 8 && sizeof(struct late_row) == 9 * sizeof(uint16_t),
               "Unexpected LATE layout");
_Static_assert(LATE_OFFSET + LATE_BYTES <= 2048 * sizeof *g_x0, "JOIN and LATE overflow");
_Static_assert(_Alignof(float) % _Alignof(struct late_row) == 0 &&
               LATE_OFFSET % _Alignof(struct late_row) == 0, "LATE scratch alignment");
"""


SCHEDULE = r"""        /* Asignar antes de los posibles huecos. Ambas ramas parten de SMOOTH. */
        const bool post_cal = i >= ANCHOR_CAL;
        if (anchor_run) anchor_run->smooth[i].b = post_cal;
        struct late_row *late_slot = late_rows && post_cal ? &late_rows[i] : NULL;
        uint16_t late_assignment = 0;
        if (late_slot) {
            unsigned pair = (i - ANCHOR_CAL) / 2;
            late_assignment = late_arm(i) | ((pair & 1U) << 2);
            late_slot->flags = late_assignment;
        }"""


REPORT = r"""        /* Informar tambien los huecos. Los ceros de calibracion no son medidas. */
        for (int i = 0; i < phase_count; i++) {
            const struct late_row *p = &late_rows[i];
            unsigned flags = p->flags;
            printf("LATE i=%d b=%u applied=%u parity=%u err=%u d0=%d d1=%d "
                   "t01=%d t23a=%d t23b=%d n4=%d n8=%d n23=%d\n",
                   i, flags & 1U, (flags >> 1) & 1U, (flags >> 2) & 1U, (flags >> 3) & 1U,
                   p->d0, p->d1, p->t01, p->t23a, p->t23b, p->n4, p->n8, p->n23);
        }
        discard(late_rows, LATE_BYTES);
        late_rows = NULL;
"""


def instrument(staged, hold=False):
    """Transfiere el calendario original a LATE y limita el prestamo al analisis de SI."""
    schedule = make_smoothhold.HOLD if hold else make_smooth.CROSSOVER
    capacity = 104 if hold else 96
    if ('struct late_row' in staged or 'struct replica_row' in staged
            or staged.count(make_reuse.report(False)) != 1
            or staged.count('probe_report(&run);') != 1
            or staged.count('g_x1 = g_x0 + 2048;') != 1
            or staged.count(f'PHASE_CAPACITY = {capacity} }};') != 1):
        raise ValueError('Expected REUSE with matching capacity and free space after JOIN')
    staged = once(staged, schedule, once(schedule, 'static int smooth_arm(', 'static int late_arm('))
    marker = 'static int16_t *join_soft;'
    staged = once(staged, marker, marker + '\n' + late_phy.DECL + STORAGE)
    marker = '        quality_rows = anchor_run->rows;'
    staged = once(staged, marker, marker + '''
        late_rows = (struct late_row *)(void *)((unsigned char *)g_x0 + LATE_OFFSET);
        discard(late_rows, LATE_BYTES);''')
    staged = once(staged, '        if (anchor_run) anchor_run->smooth[i].b = smooth_arm(i);',
                  SCHEDULE)
    marker = '        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz);'
    staged = once(staged, marker, '        late_current = late_slot;\n' + marker +
                  '\n        late_current = NULL;')
    marker = '                anchor_run->smooth[i] = (struct smooth_row){.b = smooth_arm(i)};'
    staged = once(staged, marker, '''                anchor_run->smooth[i] = (struct smooth_row){.b = post_cal};
            if (late_slot && !row->grant)
                *late_slot = (struct late_row){.flags = late_assignment};''')
    return once(staged, make_smooth.REPORT, make_smooth.REPORT + REPORT)


def late(source):
    """Mantiene las 44 parejas cruzadas y la inversion de REUSE."""
    return instrument(make_reuse.reuse(source))


def downlink(source):
    """Aplica LATE al PHY de REUSE con una sola FFT por simbolo."""
    return late_phy.transform(make_reuse.downlink(source, shadow=False))


def stage(generator, args):
    """Verifica ambos textos y su interfaz compartida antes de escribir los destinos."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = generator(src.read_text(encoding='utf8'))
    dl_text = downlink(dl.read_text(encoding='utf8'))
    if main_text.count(late_phy.DECL) != 1 or dl_text.count(late_phy.DECL) != 1:
        raise ValueError('Expected a single shared LATE interface')
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(late, sys.argv[1:])
