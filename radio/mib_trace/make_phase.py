# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage public broadcast phase diagnostics from the paired receiver sources."""
from pathlib import Path
import sys

from make_gap import once


STORAGE = r"""
/* Store deltas only. No samples, absolute timestamps or message contents. */
enum { PHASE_BLOCK = 8, PHASE_CAPACITY = 96 };
static struct phase_row {
    int64_t offset, dt;
    int step;
    int16_t cp;
    int8_t phase, rv;
    uint8_t arm, ok, work, lock, grant, crc, uper, veto;
} *phase_rows;
static int phase_count, phase_mode = -1;
extern int si_used_rv;

/* Alternate balanced blocks for crossover runs or hold a fixed arm. */
static int phase_arm(int i)
{
    int block = i / PHASE_BLOCK;
    return phase_mode >= 2 ? phase_mode - 2 : phase_mode ^ (block == 1 || block == 2);
}
"""

ALLOCATE = r"""    /* Reserve internal memory after the receiver and fixtures have initialized. */
    phase_rows = heap_caps_calloc(PHASE_CAPACITY, sizeof *phase_rows,
                                  MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    if (!phase_rows) {
        puts("ERR init=-78");
        fflush(stdout);
        vTaskDelete(NULL);
        return;
    }
"""

COMMAND = r"""    /* Accept phase selection only for an explicit fast public broadcast run. */
    phase_mode = -1;
    if (!strncmp(line,"phase",5)) {
        if (line[5] < '0' || line[5] > '3' || strncmp(line+6," fast mib ",10)) {
            puts("ERR command");
            return;
        }
        phase_mode = line[5] - '0';
        line += 7;
    }
"""

LOOP = r"""    int attempts = directed ? 36 : 12;
    if (phase_mode >= 0) attempts = phase_mode < 2 ? 4 * PHASE_BLOCK : PHASE_CAPACITY;
    for (int i = 0; i < attempts; i++) {
        struct phase_row *row = phase_mode >= 0 ? &phase_rows[i] : NULL;"""

PROJECT = r"""        int ppb = (int)llround((period / frame_cycles - 1.0) * 1e9);
        uint64_t at = projected_at(origin, 2 * frame_cycles, ppb, earliest, &step), t;
        if (row) {
            /* Keep the first unexpired compatible point on the original clock grid. */
            row->arm = phase_arm(i);
            if (i) {
                uint64_t minimum = prior_step + (phase_rows[i-1].arm == row->arm ? 2 : 3);
                if (step < minimum) step = minimum;
            }
            if (((sfn + (sfn & 1) + 2 * step) & 3U) != 2U * row->arm) step++;
            double grid_period = 2 * frame_cycles * (1.0 + ppb * 1e-9);
            at = origin + (uint64_t)llround(step * grid_period);
            row->step = i ? (int)(step - prior_step) : 0;
            row->phase = row->rv = -1;
            phase_count = i + 1;
        }"""

INSPECT = r"""        /* Record only changes caused by this inspection, including a failed decode. */
        int grants_before = s->grants, crc_before = s->si_crc, parsed_before = status_counts[0];
        if (row && turn >= 0) row->phase = (sfn + gap) & 7;
        uint32_t begin_work=sdr_cycles32();
        inspect_capture(s,b.words,cp,fallback_cfo);
        work_cycles+=sdr_cycles32()-begin_work;
        if (row) {
            row->work = 1;
            row->grant = s->grants > grants_before;
            row->crc = s->si_crc > crc_before;
            row->uper = status_counts[0] > parsed_before;
            row->rv = si_used_rv;
        }"""

REPORT = r"""    /* Emit one record per scheduled attempt only after finishing the sweep. */
    for (int i = 0; i < phase_count; i++) {
        const struct phase_row *r = &phase_rows[i];
        printf("PH i=%d arm=%d ok=%d work=%d step=%d phase=%d rv=%d offset=%lld cp=%d lock=%d grant=%d crc=%d uper=%d veto=%d dt=%lld\n",
               i,r->arm,r->ok,r->work,r->step,r->phase,r->rv,(long long)r->offset,
               r->cp,r->lock,r->grant,r->crc,r->uper,r->veto,(long long)r->dt);
    }
    discard(phase_rows, phase_count * sizeof *phase_rows);
    phase_count = 0;
"""


def app(source):
    """Keep the baseline commands and all aggregate diagnostics intact."""
    def insert(anchor, extra, before=False):
        nonlocal source
        source = once(source, anchor, extra + anchor if before else anchor + extra)

    insert('static unsigned ready40;', STORAGE)
    insert('    after_init = heap_snapshot_now();', ALLOCATE, True)
    insert('    paired=!strncmp(line,"dualpair ",9);', COMMAND, True)
    source = once(source, '    for (int i = 0; i < (directed ? 36 : 12); i++) {', LOOP)
    source = once(source, '        uint64_t at = projected_at(origin, 2 * frame_cycles, '
                  '(int)llround((period / frame_cycles - 1.0) * 1e9), earliest, &step), t;', PROJECT)
    insert('        if (!capture(s, at - 20 * us, false, &b, &t)) continue;',
           '\n        if (row) row->ok = 1;')
    insert('            uint64_t dt=t-prior_t;', '\n            if (row) row->dt = (int64_t)dt;')
    insert('        if (offset < 0 || offset > 40 * us) continue;',
           '        if (row) row->offset = offset;\n', True)
    insert('        cp_ticks+=sdr_cycles32()-stamp;', '''
        if (row) {
            row->cp = cp - nominal;
            row->lock = locked;
        }''')
    insert('    mask_bins[1][b]++;',
           '\n    if (phase_count) phase_rows[phase_count-1].veto = b != 0;')
    source = once(source, '''        uint32_t begin_work=sdr_cycles32();
        inspect_capture(s,b.words,cp,fallback_cfo);
        work_cycles+=sdr_cycles32()-begin_work;''', INSPECT)
    insert('    printf("GRID links=', REPORT, True)
    return source


def downlink(source):
    """Expose the redundancy version from this grant only, even if decoding fails."""
    source = once(source, 'int si_used_cfi;', 'int si_used_cfi, si_used_rv;')
    source = once(source, '    si_used_cfi = 0;', '    si_used_cfi = 0;\n    si_used_rv = -1;')
    return once(source, 'si_used_cfi = cfi;',
                'si_used_cfi = cfi;\n    si_used_rv = (unsigned)grant.rv <= 3U ? (int)grant.rv : -1;')


if __name__ == '__main__':
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in sys.argv[1:])
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = app(src.read_text(encoding='utf8'))
    dl_text = downlink(dl.read_text(encoding='utf8'))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')
