# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instrument staged full_hyper sources for aggregate public SF5 diagnostics."""
import sys
from pathlib import Path


def once(source, anchor, replacement):
    """Reject drift or repeated instrumentation before writing either source."""
    if source.count(anchor) != 1:
        raise ValueError(f"Expected one occurrence of {anchor!r}")
    return source.replace(anchor, replacement)


COUNTERS = r"""
#include <stdio.h>

/* One public block at a time. Keep no payload or individual observations. */
enum gap_index { GAP_E, GAP_PROCESSED, GAP_TRUNCATED, GAP_PARTIAL, GAP_ZERO,
                 GAP_CLIPPED, GAP_NONFINITE, GAP_SHORT_BLOCK, GAP_PARTIAL_BLOCK, GAP_COUNT };
struct gap_block {
    unsigned count[GAP_COUNT], accepted;
    bool turbo;
};
static struct {
    unsigned grants, pre, turbo, accepted[4], exhausted, uniform;
    unsigned totals[2][GAP_COUNT];
} gap_session;

static void gap_finish(const struct gap_block *block, int result)
{
    if (result < 0) {
        if (block->turbo) gap_session.turbo++;
        else gap_session.pre++;
        return;
    }
    if (block->accepted) gap_session.accepted[block->accepted - 1]++;
    else gap_session.exhausted++;
    for (int i = 0; i < GAP_COUNT; i++)
        gap_session.totals[!block->accepted][i] += block->count[i];
}

/* Only the session reporter performs output. */
void gap_report(int mode);
void gap_report(int mode)
{
    static const char keys[] = "eptszcnbr";
    _Static_assert(sizeof(keys) == GAP_COUNT + 1, "GAP keys");
    printf("GAP mode=%d g=%u pre=%u turbo=%u", mode, gap_session.grants,
           gap_session.pre, gap_session.turbo);
    for (int i = 0; i < 4; i++) printf(" i%d=%u", i + 1, gap_session.accepted[i]);
    printf(" x=%u u=%u", gap_session.exhausted, gap_session.uniform);
    for (int side = 0; side < 2; side++)
        for (int i = 0; i < GAP_COUNT; i++)
            printf(" %c%c=%u", side ? 'x' : 'a', keys[i], gap_session.totals[side][i]);
    putchar('\n');
    memset(&gap_session, 0, sizeof(gap_session));
}
"""


def instrument(source):
    """Only esp_sdr_si_from_capture attaches a counter to the control context."""
    anchor = "struct dl_control_crs {"
    source = once(source, anchor, COUNTERS + anchor + "\n    struct gap_block *gap;")
    anchor = "static int pdsch_turbo("
    source = once(source, anchor, anchor + "struct gap_block *gap, ")
    anchor = "if (zero < payload_bytes && ones < payload_bytes &&"
    source = once(source, anchor, """if (gap && (zero == payload_bytes || ones == payload_bytes))
            gap_session.uniform++;
        """ + anchor)
    anchor = "*crc_ok = 1;\n\t\t\tbreak;"
    source = once(source, anchor, "if (gap) gap->accepted = iteration + 1;\n            " + anchor)
    anchor = "int kidx_in=0;"
    source = once(source, anchor, """struct gap_block *gap = control ? control->gap : NULL;
    """ + anchor)
    anchor = "if ((start + offset[l]) * RS_DOWN >= n * RS_UP) break;"
    source = once(source, anchor, """if ((start + offset[l]) * RS_DOWN >= n * RS_UP) {
            if (gap) gap->count[GAP_TRUNCATED] += NSYM - l;
            break;
        }
        /* The last interpolated FFT sample only needs its right neighbor
         * when its fractional weight is nonzero. Include cached symbols. */
        if (gap) {
            int64_t first_sample = (int64_t)start + offset[l];
            int64_t last_sample = first_sample + NFFT - 1;
            if (first_sample < 0 || last_sample * RS_DOWN > (int64_t)(n - 1) * RS_UP)
                gap->count[GAP_PARTIAL]++;
        }""")
    anchor = "int16_t lv=(int16_t)(llr>127?127:llr<-127?-127:llr);"
    source = once(source, anchor, """/* IEEE binary32 magnitude survives finite math assumptions.
                 * Finite values below one truncate to zero. */
                if (gap) {
                    uint32_t magnitude;
                    _Static_assert(sizeof(llr) == sizeof(magnitude), "binary32");
                    memcpy(&magnitude, &llr, sizeof(magnitude));
                    magnitude &= 0x7fffffffU;
                    if (magnitude >= 0x7f800000U) gap->count[GAP_NONFINITE]++;
                    else if (magnitude > 0x42fe0000U) gap->count[GAP_CLIPPED]++;
                    else if (magnitude < 0x3f800000U) gap->count[GAP_ZERO]++;
                }
                """ + anchor)
    source = once(source, "demap_done:;", """demap_done:;
    if (gap) {
        gap->count[GAP_E] = E;
        gap->count[GAP_PROCESSED] = kidx_in;
        gap->count[GAP_SHORT_BLOCK] = kidx_in < E;
        gap->count[GAP_PARTIAL_BLOCK] = gap->count[GAP_PARTIAL] != 0;
    }""")
    anchor = "int result = tdec ? pdsch_turbo(tdec,"
    source = once(source, anchor, """if (gap) gap->turbo = true;
    int result = tdec ? pdsch_turbo(gap, tdec,""")
    anchor = "public_grants++;"
    source = once(source, anchor, anchor + """
    struct gap_block block = {0};
    if (sf == 5) {
        gap_session.grants++;
        control.gap = &block;
    }""")
    anchor = "if ((size_t)(grant.K / 8) > capacity) return -ENOSPC;"
    source = once(source, anchor, """if ((size_t)(grant.K / 8) > capacity) {
        if (control.gap) gap_session.pre++;
        return -ENOSPC;
    }""")
    anchor = "cfi, cinit, grant.K, bits, out, &crc, &control);"
    return once(source, anchor, anchor + "\n    if (control.gap) gap_finish(&block, ret);")


def main(app, phy):
    """Transform only the staged pair after validating both input layouts."""
    if (app.parts[-4:] != ("apps", "cell_scan", "main", "app_main.c") or
            phy.parts[-4:] != ("src", "components", "lte_phy", "dl_rar.c")):
        raise ValueError("Expected staged cell_scan and lte_phy sources")
    anchor = '    printf("HYP mode='
    report = once(app.read_text(encoding="utf-8"), anchor,
                  "    extern void gap_report(int mode);\n    gap_report(directed);\n" + anchor)
    decoder = instrument(phy.read_text(encoding="utf-8"))
    app.write_text(report, encoding="utf-8")
    phy.write_text(decoder, encoding="utf-8")


if __name__ == "__main__":
    main(*(Path(name).resolve() for name in sys.argv[1:]))
