# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage per-slot public SI quality diagnostics on the paired crossover sweep."""
from pathlib import Path
import re
import sys

from make_crossmix import crossmix
from make_gap import once
from make_pairsib import paired_downlink
from quality_phy import DECL, transform


STORAGE = r"""
/* Fast SI leaves the second acquisition buffer idle until the end of report. */
static struct quality_row *quality_rows;
enum { QUALITY_BYTES = PHASE_CAPACITY * sizeof(struct quality_row) };
_Static_assert(QUALITY_BYTES <= QUALITY_FLOATS * sizeof *g_x1, "Quality scratch overflow");
_Static_assert(_Alignof(struct quality_row) <= _Alignof(float), "Quality scratch alignment");
"""

START = r"""    /* Clear all scheduled slots, including any skipped before inspection. */
    if (plan == 2 && (phase_mode == 2 || phase_mode == 3)) {
        quality_rows = (struct quality_row *)(void *)g_x1;
        discard(quality_rows, QUALITY_BYTES);
    }
"""

INSPECT = r"""        quality_current = quality_rows ? &quality_rows[i] : NULL;
        inspect_capture(s,b.words,cp,fallback_cfo);
        quality_current = NULL;"""

FINISH = r"""
            /* A grant rejected before PDSCH has no usable quality estimate. */
            if (quality_rows) {
                struct quality_row *q = &quality_rows[i];
                if (!row->grant) *q = (struct quality_row){0};
                else if (!q->nr) q->invalid = 1;
            }"""

REPORT = r"""    /* Print only aggregate metrics, after the final scheduled capture. */
    if (quality_rows) {
        for (int i = 0; i < phase_count; i++) {
            const struct quality_row *q = &quality_rows[i];
            printf("QUAL i=%d rb=%d nr=%d cfi=%d k=%d n0=%d n1=%d d0=%d d1=%d "
                   "f01=%d f23=%d t01=%d angle=%d invalid=%d\n",
                   i, q->rb, q->nr, q->cfi, q->k, q->n0, q->n1, q->d0, q->d1,
                   q->f01, q->f23, q->t01, q->angle, q->invalid);
        }
        discard(quality_rows, QUALITY_BYTES);
        quality_rows = NULL;
    }
"""


def quality(source):
    """Check the existing scratch layout without changing acquisition or pairing."""
    staged = crossmix(source)
    total, = re.findall(r'g_x0 = malloc\((\d+) \* sizeof\(float\)\);', staged)
    offset, = re.findall(r'g_x1 = g_x0 \+ (\d+);', staged)
    available = int(total) - int(offset)
    if available <= 0:
        raise ValueError('Missing secondary acquisition buffer')
    storage = STORAGE.replace('QUALITY_FLOATS', str(available))
    anchor = 'extern int si_used_rv;'
    staged = once(staged, anchor, anchor + '\n' + DECL + storage)
    anchor = '    int attempts = directed ? 36 : 12;'
    staged = once(staged, anchor, START + anchor)
    staged = once(staged, '        inspect_capture(s,b.words,cp,fallback_cfo);', INSPECT)
    anchor = '            row->grant = s->grants > grants_before;'
    staged = once(staged, anchor, anchor + FINISH)
    anchor = '    discard(phase_rows, phase_count * sizeof *phase_rows);'
    return once(staged, anchor, REPORT + anchor)


if __name__ == '__main__':
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in sys.argv[1:])
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = quality(src.read_text(encoding='utf8'))
    dl_text = transform(paired_downlink(dl.read_text(encoding='utf8')))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')
