# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instrument a temporary copy of NoModem dl_rar.c for the PBCH receiver."""
from pathlib import Path
import sys

HELPERS = """
#include "driftpb_diag.h"
#include <math.h>
bool pbch_fixed;
struct pbch_diag pbch_probe;
_Static_assert(NCRS == 100, "Unexpected pilot grid");

/* The last ppm may round above unity in single precision. */
static int pbch_ppm(float num, float den)
{
    if (!isfinite(num) || !isfinite(den) || num < 0 || !(den > 0)) return -1;
    float ratio = num / den;
    if (!isfinite(ratio) || ratio > 1.0001f) return -1;
    return (int)lroundf(fminf(ratio, 1.0f) * 1000000.0f);
}

/* Twelve central pilots and ten adjacent pairs excluding the DC gap. */
static void pbch_channel(const cplxf *h, int *coherence, int *energy)
{
    float x = 0, y = 0, power = 0, re = 0, im = 0;
    for (int i = 44; i < 56; i++) {
        float a = crealf(h[i]), b = cimagf(h[i]);
        power += a*a + b*b;
        if (i == 49 || i == 55) continue;
        float c = crealf(h[i+1]), d = cimagf(h[i+1]);
        x += a*a + b*b;
        y += c*c + d*d;
        re += a*c + b*d;
        im += a*d - b*c;
    }
    *coherence = pbch_ppm(re*re + im*im, x*y);
    float mean = power / 12.0f;
    if (isfinite(mean) && mean > 0) {
        float db = 1000.0f * log10f(mean);
        if (isfinite(db)) *energy = (int)lroundf(db);
    }
}

/* Reuse scratch space before the original sequence starts. No extra Viterbi. */
static int pbch_repetition(const float *soft, float *seq, float *acc)
{
    float den = 0, best = -1;
    bool split = pbch_fixed && g_mib_fstd;
    float pair_den[2] = {0}, pair_best[2] = {0};
    /* A group of eight soft values contains the 02 and 13 pairs.
     * Each repetition spans 120 values so group membership is invariant. */
    if (split) {
        for (int i = 0; i < 480; i++) pair_den[(i % 8) >= 4] += soft[i]*soft[i];
    }
    for (int i = 0; i < 480; i++) den += soft[i]*soft[i];
    if (!isfinite(den) || !(den > 0)) return -1;
    srsran_sequence_state_t diag_state;
    srsran_sequence_state_init(&diag_state, PCI);
    for (int seg = 0; seg < 4; seg++) {
        srsran_sequence_state_gen_f(&diag_state, 1.0f, seq, 480);
        for (int i = 0; i < 120; i++) acc[i] = 0;
        for (int i = 0; i < 480; i++) acc[i % 120] += soft[i] * seq[i];
        float score = 0;
        for (int i = 0; i < 120; i++) score += acc[i]*acc[i];
        if (!isfinite(score)) return -1;
        /* Keep the first common maximum even when a pair prefers another phase. */
        if (score > best) {
            best = score;
            if (split) {
                pair_best[0] = pair_best[1] = 0;
                for (int i = 0; i < 120; i++) pair_best[(i % 8) >= 4] += acc[i]*acc[i];
            }
        }
    }
    int common = pbch_ppm(best, 4.0f * den);
    if (split && common >= 0) {
        pbch_probe.r02 = pbch_ppm(pair_best[0], 4.0f * pair_den[0]);
        pbch_probe.r13 = pbch_ppm(pair_best[1], 4.0f * pair_den[1]);
    }
    return common;
}
"""


def instrument(source):
    """Check all insertion points before writing the temporary source."""
    def insert(anchor, addition):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f"Unexpected decoder layout at {anchor}")
        source = source.replace(anchor, anchor + addition)

    if "pbch_probe" in source:
        raise ValueError("Already instrumented")
    insert("static bool g_mib_fstd;", HELPERS)
    insert("g_mib_fstd = false;", "\n    pbch_probe = pbch_empty();")
    insert("g_mib_fstd = true;", "\n        pbch_probe.fstd = 1;")
    insert("if (ret == 1 && mib->ports != 4) {", "\n            pbch_probe.port = 1;")
    insert("hp3[i] = grid_at(td, kp[i]) * conjf(ref[i]);", """
        if (pbch_fixed) {
            pbch_channel(hp2, &pbch_probe.h2, &pbch_probe.e2f);
            pbch_channel(hp3, &pbch_probe.h3, &pbch_probe.e3f);
        }""")
    insert("hp1[i] = grid_at(td, kp[i]) * conjf(ref[i]);", """
    if (!g_mib_fstd) {
        pbch_channel(hp0, &pbch_probe.a, &pbch_probe.e);
        pbch_channel(hp1, &pbch_probe.b, &pbch_probe.g);
    }""")
    insert("if (!seq || !acc || !pm || !tb) return -13;", """
    int repeat_ppm = pbch_repetition(soft, seq, acc);
    if (g_mib_fstd) pbch_probe.f = repeat_ppm;
    else pbch_probe.r = repeat_ppm;""")
    insert("int degenerate = (v == 0);", """
                if (degenerate) {
                    if (g_mib_fstd) pbch_probe.degf = 1;
                    else pbch_probe.deg = 1;
                }""")
    return source


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if path.name != "dl_rar.c":
        raise ValueError("Expected temporary dl_rar.c")
    raw = path.read_bytes()
    updated = instrument(raw.decode("utf8").replace("\r\n", "\n"))
    if b"\r\n" in raw:
        updated = updated.replace("\n", "\r\n")
    path.write_bytes(updated.encode("utf8"))
