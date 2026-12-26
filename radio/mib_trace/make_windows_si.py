# SPDX-License-Identifier: AGPL-3.0-or-later
"""Instrument primary broadcast calls only, without changing vote criteria."""
from make_paired_si import base, once, pair_app, pair_phy, Path

def app(source):
    s = pair_app(source)
    s = once(s, "static int paired[", """extern int window_slot, window_counts[3][9], window_bad;
extern void window_reset(void);
static int original_index;
static int paired[""")
    s = once(s, "    int voted = esp_sdr_cfi4", """    window_slot = retry ? 0 : original_index;
    int voted = esp_sdr_cfi4""")
    s = once(s, "    esp_sdr_dl_set_cfo(saved_cfo);", """    window_slot = 0;
    esp_sdr_dl_set_cfo(saved_cfo);""")
    s = once(s, "i < 12; i++) {\n        uint64_t at = projected_at(origin, 2 * frame_cycles,", "i < 36; i++) {\n        uint64_t at = projected_at(origin, 2 * frame_cycles,")
    s = once(s, "        s->si_pairs++;", """        /* Assign before capture so a missed deadline keeps its position. */
        original_index = ++s->si_pairs;""")
    return once(s, "    clear_pair();", r'''    clear_pair();
    printf("WIN bad=%d", window_bad);
    for (int a = 0; a < 3; a++)
        for (int b = 0; b < 9; b++) printf(" w%d%d=%d", a, b, window_counts[a][b]);
    putchar('\n');
    window_reset();''')

def phy(source):
    s = pair_phy(source)
    header = Path(__file__).with_name("cfi_windows.inc").read_text(encoding="ascii")
    s = once(s,"static void cfi_grid(",header+"\nstatic void cfi_grid(")
    return once(s,"    out->value = cfi_vote(soft,", "    window_add(soft);\n    out->value = cfi_vote(soft,")

if __name__ == "__main__":
    base.generate_app, base.generate_decoder = app, phy
    base.main()
