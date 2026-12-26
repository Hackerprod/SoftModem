# SPDX-License-Identifier: AGPL-3.0-or-later
"""Generate a paired DC subtraction control inside a temporary receiver export."""
import argparse
from pathlib import Path
from tempfile import NamedTemporaryFile

import make_frontstats as front


def replace_once(source, anchor, change):
    """Reject stale layouts before writing either temporary target."""
    if source.count(anchor) != 1:
        raise ValueError(f"Unexpected layout at {anchor!r}")
    return source.replace(anchor, change)


def generate(source):
    """Pair each original CFO with the same CFO after input bias removal."""
    app = front.generate(source)
    edits = (
        ("""
            if (r.stage == 4 && r.pred >= 0 && r.pred <= 640)
                measure_front(&r.front, b.words, b.count, r.pred);""", ""),
        ("static void measure_front(struct front_stats *out, const uint32_t *words, int count, int pred)",
         """static void measure_front(struct front_stats *out, const uint32_t *words,
                          int count, int pred, float mean[2])"""),
        ("    double energy = (double)ii + qq;", """    /* Means remain local to this capture and never enter the trace. */
    mean[0] = (float)si / n;
    mean[1] = (float)sq / n;
    double energy = (double)ii + qq;"""),
        ('#include "driftpb_diag.h"', """#include "driftpb_diag.h"
extern const float *pbch_dc_mean;"""),
        ("int branch, int start, float cfo)", "int branch, int start, float cfo, const float mean[2])"),
        ("    pbch_fixed = branch == 0;", """    /* Enable identical pilot diagnostics on both residual branches. */
    pbch_fixed = branch == 0 || branch == 2;
    pbch_dc_mean = branch >= 2 ? mean : NULL;"""),
        ("    pbch_fixed = false;", """    pbch_dc_mean = NULL;
    pbch_fixed = false;"""),
        ("    float cfo[branches] = {residual, NAN, NAN, NAN};",
         "    float cfo[2] = {residual, NAN};"),
        ("struct trace *r, float cfo[branches])", "struct trace *r, const float cfo[2])"),
        ("""    cfo[2] = (float)chip_median(copy, drift_window);
    if (state->count == drift_window) state->first = cfo[2];
    cfo[3] = cfo[0] + (cfo[2] - state->first);""",
         """    /* Historical CFO estimates are reported only. */
    float med = (float)chip_median(copy, drift_window);
    if (state->count == drift_window) state->first = med;
    float delta = cfo[0] + (med - state->first);"""),
        ("(double)cfo[2] * 1000", "(double)med * 1000"),
        ("(double)cfo[3] * 1000", "(double)delta * 1000"),
        ("""        for (int i = 0; i < branches; i++) {
            int branch = (i + k) % branches;
            if (isfinite(cfo[branch])) decode_branch(s, r, words, branch, r->pred, cfo[branch]);
        }""", """        /* Require the same complete input for both members of every pair. */
        float mean[2] = {0};
        measure_front(&r->front, words, burst_n, r->pred, mean);
        if (r->front.rail != INT_MIN) {
            for (int i = 0; i < branches; i++) {
                int branch = (i + k) % branches;
                float hz = cfo[branch % 2];
                if (isfinite(hz)) decode_branch(s, r, words, branch, r->pred, hz, mean);
            }
        }
        discard(mean, sizeof(mean));"""),
    )
    for old, new in edits:
        app = replace_once(app, old, new)
    return app


def decoder(source):
    """Limit the borrowed means to the float PBCH symbols before rotation."""
    if source.count("bool pbch_fixed;") != 1 or "pbch_dc_mean" in source:
        raise ValueError("Expected a fresh driftpb decoder")
    start = source.index("static __attribute__((noclone)) void demod_full_symbol(")
    stop = source.index("\n}", start)
    body = source[start:stop]
    header = """/* The sole receiver lends this pointer during synchronous MIB decode only. */
const float *pbch_dc_mean;

"""
    body = replace_once(body, "\tint off[NSYM]; sym_offsets(off);",
                        """\tconst float *mean = !fast && osym >= 7 && osym <= 10 ? pbch_dc_mean : NULL;
\tint off[NSYM]; sym_offsets(off);""")
    anchor = "\t\tfloat outr, outi;\n\t\tif (cfo_on) {"
    body = replace_once(body, anchor, """\t\t/* Subtract in ADC units after interpolation and before CFO correction. */
\t\tif (mean) {
\t\t\txr -= mean[0];
\t\t\txi -= mean[1];
\t\t}
""" + anchor)
    return source[:start] + header + body + source[stop:]


def main():
    """Prepare both sources before replacing files in the same temporary export."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app", type=Path)
    parser.add_argument("phy", type=Path)
    args = parser.parse_args()
    app, phy = args.app.resolve(), args.phy.resolve()
    if (args.app.is_symlink() or args.phy.is_symlink() or app.parent == front.SOURCE.parent
            or app.name != "app_main.c" or phy.name != "dl_rar.c"
            or app.parent.parent.parent.parent != phy.parent.parent.parent
            or app.parent.parts[-3:] != ("apps", "cell_scan", "main")
            or phy.parent.parts[-2:] != ("components", "lte_phy")):
        parser.error("Expected matching temporary scanner and PHY paths")
    raw = phy.read_bytes()
    updated = decoder(raw.decode("utf8").replace("\r\n", "\n"))
    if b"\r\n" in raw:
        updated = updated.replace("\n", "\r\n")
    outputs = ((app, generate(front.SOURCE.read_text(encoding="ascii")).encode("ascii")),
               (phy, updated.encode("utf8")))
    pending = []
    try:
        for path, content in outputs:
            with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
                pending.append((Path(tmp.name), path))
                tmp.write(content)
        for tmp, path in pending:
            tmp.replace(path)
    finally:
        for tmp, path in pending:
            tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
