# SPDX-License-Identifier: AGPL-3.0-or-later
"""Add scalar diagnostics to a temporary copy of the passive drift receiver."""
import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile

SOURCE = Path(__file__).resolve().with_name("driftpb_main.c")
FIELDS = "fpow_milli frail fpeak fdc_ppm fnc_ppm fiq_ppm ftone_ppm fus".split()

METER = r"""/* Composite input over the projected four symbols only. No sample storage. */
struct front_stats {
    int pow_milli, rail, peak, dc_ppm, nc_ppm, tone_ppm, duration_us;
    int64_t iq_ppm;
};

/* The 16 MHz bank maps 24 decoder samples to 25 input samples.
 * Count rails by component and peak by instantaneous complex power.
 * Missing or undefined quantities retain INT_MIN. */
static void measure_front(struct front_stats *out, const uint32_t *words, int count, int pred)
{
    enum { n = 4575 };
    if (!words || pred < 0 || pred > 640) return;
    int start = 8000 + (pred * 25 + 12) / 24;
    if (start + n > count) return;
    uint64_t begin = sdr_cycles64();
    /* Each signed ten bit component contributes at most 512 squared.
     * Per axis sums fit in int. Combine them only after widening. */
    _Static_assert(n <= INT_MAX / (512 * 512), "Moment overflow");
    int si = 0, sq = 0, ii = 0, qq = 0, iq = 0, rail = 0, peak = 0;
    const double step = 2.0 * acos(-1.0) * 165000.0 / 16000000.0;
    const float dc = (float)cos(step), ds = (float)sin(step);
    float c = 1, s = 0, re = 0, im = 0, norm = 0;
    for (int j = 0; j < n; j++) {
        uint32_t word = words[start + j];
        int i = esp_sdr_rx_i(word), q = esp_sdr_rx_q(word);
        int power = i * i + q * q;
        if (power > peak) peak = power;
        rail += (i == -512 || i == 511) + (q == -512 || q == 511);
        si += i;
        sq += q;
        ii += i * i;
        qq += q * q;
        iq += i * q;

        /* Project onto positive 165 kHz. Refresh phase to limit float drift. */
        if ((j & 127) == 0) {
            c = (float)cos(j * step);
            s = (float)sin(j * step);
        }
        re += i * c + q * s;
        im += q * c - i * s;
        norm += c * c + s * s;
        float next = c * dc - s * ds;
        s = s * dc + c * ds;
        c = next;
    }
    double energy = (double)ii + qq;
    out->pow_milli = (int)lround(1000.0 * energy / n);
    out->rail = rail;
    out->peak = peak;
    if (energy > 0) {
        double bias = (double)si * si + (double)sq * sq;
        out->dc_ppm = (int)lround(1e6 * bias / (n * energy));
        double tone = ((double)re * re + (double)im * im) / (norm * energy);
        out->tone_ppm = (int)lround(1e6 * fmin(1.0, tone));
    }
    /* Exact integer moments scaled by n squared avoid cancellation at DC. */
    double vi = (double)n * ii - (double)si * si;
    double vq = (double)n * qq - (double)sq * sq;
    double cross = (double)n * iq - (double)si * sq;
    if (vi + vq > 0)
        out->nc_ppm = (int)lround(1e6 * hypot(vi - vq, 2 * cross) / (vi + vq));
    if (vq > 0) out->iq_ppm = llround(1e6 * vi / vq);
    out->duration_us = (int)((sdr_cycles64() - begin + us / 2) / us);
}

"""

REPORT = r"""    const struct front_stats *f = &r->front;
    printf(" fpow_milli=%d frail=%d fpeak=%d fdc_ppm=%d fnc_ppm=%d fiq_ppm=%" PRId64
           " ftone_ppm=%d fus=%d", f->pow_milli, f->rail, f->peak, f->dc_ppm,
           f->nc_ppm, f->iq_ppm, f->tone_ppm, f->duration_us);
"""


def generate(source):
    """Insert diagnostics only once and preserve the original schedule and decisions."""
    call = "            diagnose(s, &r, b.words, slot / 2, residual, t, &refs[arm], g->pci, &drift[arm]);"
    edits = (
        ("struct trace {\n", METER, "    struct front_stats front;\n"),
        ("        struct trace r = {\n", "",
         "            .front = {INT_MIN, INT_MIN, INT_MIN, INT_MIN, INT_MIN, INT_MIN, INT_MIN, INT_MIN},\n"),
        (call, "", """
            if (r.stage == 4 && r.pred >= 0 && r.pred <= 640)
                measure_front(&r.front, b.words, b.count, r.pred);"""),
        ("    putchar('\\n');", REPORT, ""),
    )
    if source.count("slots_per_arm = 366, stride_frames = 25") != 1 or "measure_front" in source:
        raise ValueError("Unexpected receiver version")
    for anchor, before, after in edits:
        if source.count(anchor) != 1:
            raise ValueError(f"Unexpected receiver layout at {anchor!r}")
        source = source.replace(anchor, before + anchor + after)
    return source


def main():
    """Replace only a separate staging app_main.c after validating all insertions."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    target = parser.parse_args().output
    if target.name != "app_main.c" or target.resolve().parent == SOURCE.parent or target.is_symlink():
        parser.error("Expected a separate staging app_main.c")
    content = generate(SOURCE.read_text(encoding="ascii"))
    with NamedTemporaryFile(dir=target.parent, delete=False) as temporary:
        path = Path(temporary.name)
    try:
        path.write_bytes(content.encode("ascii"))
        path.replace(target)
    finally:
        path.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
