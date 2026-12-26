# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repeat the fixed-window series with an isolated primary CFO contrast."""
from make_windows_si import app, phy, base, once, Path

def contrast_app(source):
    s = app(source)
    header = Path(__file__).with_name("contrast_cfo.inc").read_text(encoding="ascii")
    s = once(s,"static int paired_si(", "extern unsigned public_grants;\n" + header + "\nstatic int paired_si(")
    s = once(s,"    discard(&info, sizeof(info));\n    return len;", """    discard(&info, sizeof(info));
    if (!retry) contrast(words, start, saved_cfo, grant, len, parsed, payload);
    return len;""")
    s = once(s,"i < 36; i++) {\n        uint64_t at", "i < 12; i++) {\n        uint64_t at")
    return once(s, "    window_reset();", r'''    window_reset();
    printf("ALT missing=%d equal=%d diff=%d errors=%d", missing_cfo, equal_cfo, diff_cfo, alt_errors);
    for (int a = 0; a < 3; a++)
        for (int b = 0; b < 4; b++) printf(" a%d%d=%d", a, b, contrast_counts[a][b]);
    for (int a = 0; a < 2; a++)
        for (int b = 0; b < 3; b++) printf(" r%d%d=%d", a, b, repeat_counts[a][b]);
    putchar('\n');
    clear_contrast();''')

if __name__ == "__main__":
    base.generate_app, base.generate_decoder = contrast_app, phy
    base.main()
