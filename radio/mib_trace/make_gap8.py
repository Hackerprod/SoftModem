# SPDX-License-Identifier: AGPL-3.0-or-later
"""Extend staged GAP diagnostics only for the public SI SF5 monitor."""
import sys
from pathlib import Path

from make_gap import once


def extend_app(source):
    """Consume the public block classification once after the SIB parser."""
    anchor = "        inspect_si(payload,len);\n        prefix_mismatch+="
    return once(source, anchor, """        extern void gap_parsed(int valid);
        inspect_si(payload,len);
        gap_parsed(status_counts[0] > before);
        prefix_mismatch+=""")


def extend_phy(source):
    """Continue the same decoder state and preserve first valid CRC stopping."""
    source = once(source, "accepted[4], exhausted, uniform;", """accepted[8], exhausted, uniform;
    unsigned clipped[3], parsed[2], pending_iteration;""")
    anchor = "static void gap_finish("
    source = once(source, anchor, """/* The synchronous monitor consumes each accepted block exactly once. */
void gap_parsed(int valid);
void gap_parsed(int valid)
{
    unsigned iteration = gap_session.pending_iteration;
    gap_session.pending_iteration = 0;
    if (iteration && valid) gap_session.parsed[iteration > 4]++;
}

""" + anchor)
    anchor = "    if (block->accepted) gap_session.accepted[block->accepted - 1]++;"
    source = once(source, anchor, """    gap_session.pending_iteration = block->accepted;
    /* One count per clipped block in baseline, rescue or exhausted. */
    if (block->count[GAP_CLIPPED])
        gap_session.clipped[block->accepted ? (block->accepted > 4) : 2]++;
""" + anchor)
    anchor = "    for (int i = 0; i < 4; i++) printf(\" i%d=%u\", i + 1, gap_session.accepted[i]);"
    source = once(source, anchor, anchor.replace("i < 4", "i < 8"))
    anchor = '    printf(" x=%u u=%u", gap_session.exhausted, gap_session.uniform);'
    source = once(source, anchor, anchor + """
    printf(" cb=%u cr=%u cx=%u ub=%u ur=%u", gap_session.clipped[0],
           gap_session.clipped[1], gap_session.clipped[2],
           gap_session.parsed[0], gap_session.parsed[1]);""")
    anchor = "for (int iteration = 0; iteration < 4; iteration++) {"
    source = once(source, anchor, """/* Continue only the monitored SF5 block after four unsuccessful calls. */
    const int limit = gap ? 8 : 4;
    for (int iteration = 0; iteration < limit; iteration++) {""")
    anchor = "si_used_cfi = 0;\n\tconst uint16_t rnti = 0xffff;"
    return once(source, anchor, "if (sf == 5) gap_session.pending_iteration = 0;\n    " + anchor)


def main(app, phy):
    """Check both staging paths and all anchors before writing either file."""
    if (app.parts[-5:] != ("src", "apps", "cell_scan", "main", "app_main.c") or
            phy.parts[-4:] != ("src", "components", "lte_phy", "dl_rar.c") or
            app.parents[3] != phy.parents[2]):
        raise ValueError("Expected staged GAP sources from the same tree")
    report = extend_app(app.read_text(encoding="utf-8"))
    decoder = extend_phy(phy.read_text(encoding="utf-8"))
    app.write_text(report, encoding="utf-8")
    phy.write_text(decoder, encoding="utf-8")


if __name__ == "__main__":
    main(*(Path(name).resolve() for name in sys.argv[1:]))
