# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage a fixed-arm public SIB1 comparison with one turbo call per grant."""
from pathlib import Path
import sys

from make_gap import once
from make_phase import app, downlink


PAIR = r"""
/* The payload capacity includes CRC. Only the first deinterleaved block is held. */
enum { JOIN_BYTES = 128, JOIN_BITS = JOIN_BYTES * 8, JOIN_VALUES = 3 * (JOIN_BITS + 4) };
static int16_t *join_soft;
static struct join_result {
    uint8_t mix, used, trust, accepted;
} join_rows[PHASE_CAPACITY];
static int join_inverse;
static struct {
    struct join_result *current;
    int k, first_frame;
    bool second;
} join_state;

/* Wipe exactly the written values, including after skipped capture slots. */
static void join_reset(void)
{
    if (join_state.k)
        discard(join_soft, 3 * (join_state.k + 4) * sizeof *join_soft);
    memset(&join_state, 0, sizeof join_state);
}

/* Each half has a known phase and redundancy version on its fixed arm. */
static int join_rv(int phase)
{
    static const int rv[] = {0, 2, 3, 1};
    return phase >= 0 && phase < 8 && !(phase & 1) ? rv[phase / 2] : -1;
}

/* Called only on public SF5 with an active inspection and no previous CFI error. */
void sib_pair_llr(int16_t *demi, int k, int rv);
void sib_pair_llr(int16_t *demi, int k, int rv)
{
    struct join_result *j = join_state.current;
    if (!j || !j->mix || k <= 24 || k > JOIN_BITS || k % 8 ||
        rv != join_rv(phase_rows[phase_count - 1].phase)) return;
    int n = 3 * (k + 4);
    if (!join_state.second) {
        memcpy(join_soft, demi, n * sizeof *demi);
        join_state.k = k;
    } else if (join_state.k == k) {
        for (int p = 0; p < n; p++) {
            int32_t sum = (int32_t)demi[p] + join_soft[p];
            demi[p] = sum > INT16_MAX ? INT16_MAX : sum < INT16_MIN ? INT16_MIN : (int16_t)sum;
        }
        j->used = 1;
    }
}
"""

INVERSE = r"""
    join_inverse = !strncmp(line, "inv ", 4);
    if (join_inverse) {
        line += 4;
        if (strncmp(line, "phase2 ", 7) && strncmp(line, "phase3 ", 7)) {
            puts("ERR command");
            return;
        }
    }
"""

START = r"""
        /* Assignment follows scheduled pairs, including missing observations. */
        struct join_result *j = phase_mode >= 2 ? &join_rows[i] : NULL;
        if (j) {
            static const int pattern[] = {0, 1, 1, 0};
            if (!(i & 1)) join_reset();
            *j = (struct join_result){.mix = pattern[(i / 2) % 4] ^ join_inverse};
        }
"""

PREPARE = r"""
        /* Use the unwrapped frame inferred from the actual receiver timestamp. */
        bool valid_slot = j && turn >= 0 && t > frame &&
                          row->phase == 2 * row->arm + 4 * (i & 1);
        if (valid_slot && j->mix && join_soft) {
            int absolute = sfn + gap;
            join_state.second = (i & 1) != 0;
            if (!join_state.second) {
                join_state.first_frame = absolute;
                join_state.current = j;
            } else if (join_state.k && row->step == 2 && row->dt > 0 &&
                       absolute - join_state.first_frame == 4 &&
                       absolute / 8 == join_state.first_frame / 8) {
                join_state.current = j;
            }
        }
"""

FINISH = r"""
        /* The second mask arrives after turbo. Keep raw PH and strict results separate. */
        if (j) {
            join_state.current = NULL;
            bool valid = valid_slot && row->rv == join_rv(row->phase) && j->trust;
            j->accepted = valid && row->crc && row->uper;
            if ((i & 1) || !valid || row->crc) join_reset();
        }
"""

REPORT = r"""
    if (phase_mode >= 2) {
        for (int i = 0; i < phase_count; i++) {
            const struct join_result *j = &join_rows[i];
            printf("JOIN i=%d mix=%d used=%d trust=%d accepted=%d\n",
                   i, j->mix, j->used, j->trust, j->accepted);
        }
        discard(join_rows, phase_count * sizeof *join_rows);
    }
"""


def pairsib(source):
    """Bind the RAM state to one sweep and align pairs to the absolute frame grid."""
    source = app(source)

    def insert(anchor, extra, before=False):
        nonlocal source
        source = once(source, anchor, extra + anchor if before else anchor + extra)

    insert('extern int si_used_rv;', PAIR)
    insert('    phase_mode = -1;', INVERSE)
    source = once(source, '    uint8_t payload[128]={0};', '    uint8_t payload[JOIN_BYTES]={0};')
    insert('    int len=esp_sdr_si_from_capture(words,burst_n,cp,5,payload,sizeof(payload));',
           '    if (rc) join_state.current = NULL;\n', True)
    insert('    if (b) choice=4;', '''
    if (phase_mode >= 2 && phase_count)
        join_rows[phase_count - 1].trust = !rc && len >= 0 && g != 0 &&
            (unsigned)g == choice && !b && !((a | b | fast5 | fast6) & 8U);
''')
    insert('    int attempts = directed ? 36 : 12;', '''
    /* Fast SI skips pss_cfi. Reuse its idle acquisition scratch until the sweep ends. */
    _Static_assert(JOIN_VALUES * sizeof *join_soft <= 2048 * sizeof *g_x0, "Scratch overflow");
    if (phase_mode >= 2 && plan == 2) {
        join_soft = (int16_t *)(void *)g_x0;
        discard(join_soft, JOIN_VALUES * sizeof *join_soft);
    }
''', True)
    insert('        struct phase_row *row = phase_mode >= 0 ? &phase_rows[i] : NULL;', START)
    insert('            double grid_period =', '''            /* Resume at the correct half after a missed deadline. */
            if (j && ((sfn + (sfn & 1) + 2 * step) & 4U) != 4U * (i & 1)) step += 2;
''', True)
    insert('        if (row && turn >= 0) row->phase = (sfn + gap) & 7;', PREPARE)
    insert('            row->rv = si_used_rv;\n        }', FINISH)
    source = once(source, '    }\n}\nstruct trace {', '''    }
    join_reset();
    if (join_soft) {
        discard(join_soft, JOIN_VALUES * sizeof *join_soft);
        join_soft = NULL;
    }
}
struct trace {''')
    insert('    discard(phase_rows, phase_count * sizeof *phase_rows);', REPORT, True)
    return source


def paired_downlink(source):
    """Only the SF5 SI grant passes a gap block to this point after rate recovery."""
    anchor = '    int result = tdec ? pdsch_turbo(gap, tdec, demi, K, out, crc_ok) : -ENOMEM;'
    return once(downlink(source), anchor, '''    if (gap && subframe == 5 && tdec) {
        extern void sib_pair_llr(int16_t *, int, int);
        sib_pair_llr(demi, K, rv);
    }
''' + anchor)


if __name__ == '__main__':
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in sys.argv[1:])
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = pairsib(src.read_text(encoding='utf8'))
    dl_text = paired_downlink(dl.read_text(encoding='utf8'))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')
