# SPDX-License-Identifier: AGPL-3.0-or-later
"""Hold CFO fixed and compare both timing choices on every admitted burst."""
from make_paired_si import base, once, original_app, pair_phy, Path

def include(name):
    return Path(__file__).with_name(name).read_text(encoding="ascii")

def cp_phy(source):
    s=pair_phy(source)
    # Separate the two accumulators and expose only the selected primary to each.
    windows=include("cfi_windows.inc")
    code="int window_slot, window_lane;\n"
    for lane in range(2):
        part=windows.replace('int window_slot;', '').replace('window_',f'l{lane}_').replace(f'l{lane}_slot','window_slot')
        code+=part+"\n"
    s=once(s,"static void cfi_grid(",code+"static void cfi_grid(")
    return once(s,"    out->value = cfi_vote(soft,", """    if (window_slot) {
        if (window_lane) l1_add(soft);
        else l0_add(soft);
    }
    out->value = cfi_vote(soft,""")

def cp_app(source):
    s=original_app(source)
    refs=include("contrast_cfo.inc")
    refs=refs[refs.index("static int repeat_counts"):refs.index("static void contrast(")]
    code=refs+include("cp_calls.inc")+r'''
extern int l0_counts[3][9], l1_counts[3][9], l0_bad, l1_bad;
extern void l0_reset(void), l1_reset(void);
/* Emit one numeric record after the entire sweep, including empty sweeps. */
static void cp_report(void)
{
    printf("GRID bad0=%d bad1=%d", l0_bad, l1_bad);
    for (int a = 0; a < 2; a++) {
        printf(" error%d=%d votes%d=%d", a, cp_errors[a], a, cp_votes[a]);
        for (int i = 0; i < 4; i++) printf(" c%d%d=%d", a, i, cp_chosen[a][i]);
        for (int k = 0; k < 3; k++) {
            printf(" r%d%d=%d", a, k, repeat_counts[a][k]);
            for (int j = 0; j < 9; j++)
                printf(" w%d%d%d=%d", a,k,j, a ? l1_counts[k][j] : l0_counts[k][j]);
            for (int order = 0; order < 2; order++)
                for (int i = 0; i < 4; i++)
                    printf(" p%d%d%d%d=%d", a,order,k,i,cp_pairs[a][order][k][i]);
        }
    }
    putchar('\n');
    l0_reset();
    l1_reset();
    discard(contrast_first, sizeof(contrast_first));
    discard(contrast_first_size, sizeof(contrast_first_size));
    discard(repeat_counts, sizeof(repeat_counts));
    discard(cp_pairs, sizeof(cp_pairs));
    discard(cp_chosen, sizeof(cp_chosen));
    discard(cp_errors, sizeof(cp_errors));
    discard(cp_votes, sizeof(cp_votes));
}
'''
    s=s[:s.index("static void read_si(")]+code+s[s.index("static void read_cfi("):]
    s=once(s,"        read_si(s, b.words, cp, start, fallback_cfo, accepted);", """        (void)accepted;
        cp_compare(b.words, cp, start, fallback_cfo, s->si_pairs);""")
    return once(s,'    printf("SI ', '    cp_report();\n    printf("SI ')

if __name__=='__main__':
    base.generate_app,base.generate_decoder=cp_app,cp_phy
    base.main()
