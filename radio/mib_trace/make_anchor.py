# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage a frozen pilot correction for paired public SI reception."""
from pathlib import Path
import sys

from make_gap import once
from make_pairsib import paired_downlink
from make_quality import quality
from quality_phy import transform


CROSSOVER = r"""    /* The paired sweep uses four blocks of 24 slots each. */
    if (phase_mode == 2 || phase_mode == 3) {
        int group = i / 24;
        return (phase_mode - 2) ^ (group == 1 || group == 2);
    }
"""

STORAGE = r"""/* Keep the schedule and its estimate in the idle acquisition buffer. */
enum { ANCHOR_CAL = 8 };
static struct anchor_sweep {
    struct quality_row rows[PHASE_CAPACITY];
    uint8_t b[PHASE_CAPACITY];
    int16_t hz[PHASE_CAPACITY];
    int n, delta;
    uint8_t valid_mask;
} *anchor_run;
enum { QUALITY_BYTES = sizeof(struct anchor_sweep) };
_Static_assert(_Alignof(struct anchor_sweep) <= _Alignof(float), "Anchor scratch alignment");
_Static_assert(ANCHOR_CAL <= 8 && !(ANCHOR_CAL % 2) && (int)PHASE_CAPACITY > (int)ANCHOR_CAL,
               "Calibration must fit the mask and end on a pair boundary");"""

SCHEDULE = r"""/* Freeze the estimate from all valid pilot angles before scheduling slot eight.
 * The validity mask comes from the original phase and RV checks before CRC. */
static void anchor_freeze(void)
{
    double x = 0.0, y = 0.0;
    for (int k = 0; k < ANCHOR_CAL; k++) {
        const struct quality_row *q = &quality_rows[k];
        if (!(anchor_run->valid_mask & (1U << k)) || !phase_rows[k].grant || q->invalid)
            continue;
        double angle = (double)q->angle / 1000.0;
        x += cos(angle);
        y += sin(angle);
        anchor_run->n++;
    }
    /* H7 times conjugate H0 spans half a millisecond. Demodulation rotates back. */
    anchor_run->delta = (x == 0.0 && y == 0.0) ? 0 :
        (int)lround(atan2(y, x) * 1000.0 / acos(-1.0));
}

/* Schedule by pair ordinal even when a capture or timing check fails. */
static int anchor_schedule(int i)
{
    if (!anchor_run || i < ANCHOR_CAL) return 0;
    if (i == ANCHOR_CAL) anchor_freeze();
    static const uint8_t abba[] = {0, 1, 1, 0};
    int pair = (i - ANCHOR_CAL) / 2;
    anchor_run->b[i] = abba[pair % 4] ^ join_inverse;
    anchor_run->hz[i] = anchor_run->b[i] ? anchor_run->delta : 0;
    return anchor_run->hz[i];
}

"""

REPORT = r"""        /* Report the scheduled adjustment even for a missing observation. */
        for (int i = 0; i < phase_count; i++) {
            printf("ANCH i=%d b=%d hz=%d n=%d delta=%d\n",
                   i, anchor_run->b[i], anchor_run->hz[i],
                   i < ANCHOR_CAL ? 0 : anchor_run->n,
                   i < ANCHOR_CAL ? 0 : anchor_run->delta);
        }
        discard(anchor_run, QUALITY_BYTES);
        anchor_run = NULL;
        quality_rows = NULL;"""


def anchor(source):
    """Retain the original pairing, timing, trust checks and quality observations."""
    staged = once(quality(source), CROSSOVER, '')
    staged = once(staged, 'enum { QUALITY_BYTES = PHASE_CAPACITY * sizeof(struct quality_row) };',
                  STORAGE)
    marker = '/* Alternate balanced blocks for crossover runs or hold a fixed arm. */'
    staged = once(staged, marker, SCHEDULE + marker)
    staged = once(staged, '''        quality_rows = (struct quality_row *)(void *)g_x1;
        discard(quality_rows, QUALITY_BYTES);''', '''        anchor_run = (struct anchor_sweep *)(void *)g_x1;
        discard(anchor_run, QUALITY_BYTES);
        quality_rows = anchor_run->rows;''')
    marker = '        struct phase_row *row = phase_mode >= 0 ? &phase_rows[i] : NULL;'
    staged = once(staged, marker, marker + '\n        int applied_hz = anchor_schedule(i);')
    marker = '            bool valid = valid_slot && row->rv == join_rv(row->phase) && j->trust;'
    staged = once(staged, marker, marker + '''
            if (anchor_run && i < ANCHOR_CAL && valid)
                anchor_run->valid_mask |= 1U << i;''')
    staged = once(staged, '        inspect_capture(s,b.words,cp,fallback_cfo);',
                  '''        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz);
        if (anchor_run) esp_sdr_dl_set_cfo(fallback_cfo);''')
    return once(staged, '        discard(quality_rows, QUALITY_BYTES);\n        quality_rows = NULL;',
                REPORT)


if __name__ == '__main__':
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in sys.argv[1:])
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = anchor(src.read_text(encoding='utf8'))
    dl_text = transform(paired_downlink(dl.read_text(encoding='utf8')))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')
