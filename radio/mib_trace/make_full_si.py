# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build a passive public-channel receiver and paired CFI instrumentation."""
from make_grid_si import cp_phy, include, once, base, original_app, Path

def full_phy(source):
    s=cp_phy(source)
    s=once(s,'static void cfi_grid(', 'struct cfi_pair unscaled;\nstatic void cfi_grid(')
    s=once(s,'float soft[32], unused;', 'float soft[32], raw_pair[32], unused;')
    line='sfbc_soft(grid_at(td, a), grid_at(td, b), x, y, soft + 8*r + 4*p, true);'
    s=once(s,line,line+'\n            '+line.replace('soft +','raw_pair +').replace('true','false'))
    return once(s,'''    if (window_slot) {
        if (window_lane) l1_add(soft);
        else l0_add(soft);
    }''','''    /* Use exactly the same pilots and start in both measurement paths. */
    if (window_slot) { l0_add(soft); l1_add(raw_pair); }
    unscaled.value = cfi_vote(raw_pair,5,&unscaled.score,&unscaled.margin);
    unscaled.control = cfi_vote(raw_pair,6,&unscaled.control_score,&unused);''')

def full_app(source):
    s=original_app(source)
    s=s[:s.index('static void read_si(')]+include('full_si.inc')+'\n'+s[s.index('static void read_cfi('):]
    s=s[:s.index('        if (!rc && candidate(')]+'''        (void)accepted;
        inspect_capture(s,b.words,cp,fallback_cfo);
'''+s[s.index('\n    }\n}',s.index('        read_si(s,')):]
    s=s[:s.index('static bool candidate(')]+s[s.index('static bool crs_cfi('):]
    s=once(s,'    printf("SI ', '    full_report();\n    printf("SI ')
    # Keep the validated allocation order and run the offline checks before any capture.
    s=once(s,'    if (!rc && (!g_x0 || pss_init())) rc = -ENOMEM;', """    if (!rc && !g_x0) rc=-41;
    if (!rc && pss_init()) rc=-42;""")
    s=once(s,'    if (!rc) rc = sdr_phy_worker_start_on(0);','    if (!rc && sdr_phy_worker_start_on(0)) rc=-43;')
    s=once(s,'    if (!rc) rc = esp_sdr_init();','    if (!rc && esp_sdr_init()) rc=-44;')
    return once(s,'    g_x1 = g_x0 + 2048;',r'''    g_x1 = g_x0 + 2048;
    if (!rc && !fixture_check()) {
        printf("LAB");
        for (int k=0;k<11;k++) printf(" t%d=%d",k,checks[k]);
        putchar('\n');
        puts("ERR init=-77");
        fflush(stdout);
        vTaskDelete(NULL);
        return;
    }''')

if __name__=='__main__':
    import shutil,sys
    dest=Path(sys.argv[1]).resolve().parent
    if dest.parts[-3:] != ('apps','cell_scan','main') or dest==Path(__file__).parent:
        raise ValueError('Require staged receiver')
    for n in ['sib_uper.h','sib_vectors.h','sib_schema.h','../banco_cfi/overlay/apps/cell_scan/main/cfi_iq_vectors.h']:
        shutil.copyfile(Path(__file__).parent/n,dest/Path(n).name)
    base.generate_app,base.generate_decoder=full_app,full_phy
    base.main()

