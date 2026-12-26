# SPDX-License-Identifier: AGPL-3.0-or-later
"""Project SFN rollovers and isolate a time-varying SIB1 extension."""
from make_mask_si import app,phy,base,Path,once,include,sys,shutil

def hyper_app(source):
    s=app(source)
    s=once(s,'static void inspect_si(',include('hyper_compare.inc')+'''
static int turn, first_turn, has_hyper, uncertain, inferred[4];
static bool directed;
static void inspect_si(''')
    s=once(s,'        int next=(s.pos+7)&~7;', '''        has_hyper+=s.hyper_count==1;
        if (turn<0) uncertain++;
        int next=(s.pos+7)&~7;''')
    s=once(s,'            first_bits=s.pos;', '            first_bits=s.pos;\n            first_turn=turn;')
    s=once(s,'            comparisons++;','''            comparisons++;
            compare_hyper(&first_stream,&s,turn<0 || first_turn<0 ? -1 : turn-first_turn);''')
    s=once(s,'    mask_link[choice][g]++;','''    /* A unique public assignment without a negative-control hit is an
     * inferred CFI for this capture only. Never carry it to another frame. */
    int trusted = choice>=1 && choice<=3 && (!g || g==choice) ? (int)choice : 0;
    inferred[trusted]++;
    mask_link[choice][g]++;''')
    s=once(s,'    for (int i = 0; i < 12; i++) {\n        uint64_t at = projected_at(origin, 2 * frame_cycles,', '''    /* In the targeted series start about half a second before the next wrap. */
    int ahead = 1024-sfn;
    if (ahead<60) ahead+=1024;
    uint64_t earliest=directed ? (uint64_t)((ahead-50)/2) : 0;
    for (int i = 0; i < (directed ? 36 : 12); i++) {
        uint64_t at = projected_at(origin, 2 * frame_cycles,''')
    s=once(s,'1e9), 0, NULL), t;', '1e9), earliest, NULL), t;')
    s=once(s,'        inspect_capture(s,b.words,cp,fallback_cfo);','''        /* Reconstruct the actual frame from the returned timestamp, not the slot ordinal. */
        double elapsed = ((double)(t-frame) + cp/0.064)/period - 0.5;
        int gap = (int)lround(elapsed);
        turn = gap>=0 && ((sfn+gap)&1)==0 && fabs(elapsed-gap)<0.01 ? (sfn+gap)/1024 : -1;
        inspect_capture(s,b.words,cp,fallback_cfo);''')
    s=once(s,'    char *tail;', '''    directed = strncmp(line,"wrap ",5)==0;
    if (directed) line+=5;
    char *tail;''')
    return once(s,'    printf("MASK confirmed=',r'''    printf("HYP mode=%d present=%d uncertain=%d",directed,has_hyper,uncertain);
    for(int k=0;k<10;k++) printf(" h%d=%d",k,hyper_counts[k]);
    for(int k=0;k<4;k++) printf(" inferred%d=%d",k,inferred[k]);
    putchar('\n');
    discard(inferred,sizeof(inferred));
    discard(hyper_counts,sizeof(hyper_counts));
    first_turn=turn=has_hyper=uncertain=0;
    printf("MASK confirmed=''')

if __name__=='__main__':
    dest=Path(sys.argv[1]).resolve().parent
    if dest.parts[-3:]!=('apps','cell_scan','main'):raise ValueError('staging only')
    for n in ['sib_vectors.h','sib_schema.h','../banco_cfi/overlay/apps/cell_scan/main/cfi_iq_vectors.h']:
        shutil.copyfile(Path(__file__).parent/n,dest/Path(n).name)
    rows=[r for r in include('sib_schema.h').splitlines() if r.startswith('    {')]
    [hyper]=[i for i,line in enumerate(rows) if '/* hyperSFN-r13 */' in line and '{7, 10, 10,' in line]
    code=once(include('sib_uper.h'),'    int begin[9]', '    int hyper_count, hyper_value, hyper_pos;\n    int begin[9]')
    code=once(code,'        emit_field(s,id,v);',f'''        if (id=={hyper} && !s->status) {{
            s->hyper_pos=s->pos-10;
            s->hyper_value=(int)v;
            s->hyper_count++;
        }}
        emit_field(s,id,v);''')
    (dest/'sib_uper.h').write_text(code,encoding='ascii')
    base.generate_app,base.generate_decoder=hyper_app,phy
    base.main()

