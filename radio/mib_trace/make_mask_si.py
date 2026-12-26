# SPDX-License-Identifier: AGPL-3.0-or-later
"""Validate public SI control hypotheses after the unmodified SI transport call."""
from make_full_si import full_app,full_phy,include,once,base,Path
import sys,shutil

def phy(source):
    return once(full_phy(source),"unsigned public_grants;",include("public_mask.inc")+"\nunsigned public_grants;")

def app(source):
    s=full_app(source)
    s=once(s,'static void inspect_capture(','''extern unsigned public_mask(const uint32_t *,int,int,float,int);
static unsigned mask_bins[2][16], mask_link[5][4], mask_crc[5][4];
static int confirmed_slots;
static void inspect_capture(''')
    s=once(s,'''    s->grants+=g!=0;''','''    s->grants+=g!=0;
    /* Keep the original grant decision frozen. Never decode a control payload. */
    unsigned a=public_mask(words,burst_n,cp,cfo,5);
    unsigned b=public_mask(words,burst_n,cp,cfo,6);
    mask_bins[0][a]++;
    mask_bins[1][b]++;
    unsigned choice=(a==1 ? 1 : a==2 ? 2 : a==4 ? 3 : a==0 ? 0 : 4);
    if (b) choice=4;
    mask_link[choice][g]++;
    if (len>0) mask_crc[choice][g]++;''')
    s=once(s,'    full_report();',r'''    printf("MASK confirmed=%d",confirmed_slots);
    for (int i=0;i<2;i++) for (int j=0;j<16;j++) printf(" m%d_%d=%u",i,j,mask_bins[i][j]);
    for (int i=0;i<5;i++) for (int j=0;j<4;j++)
        printf(" a%d%d=%u b%d%d=%u",i,j,mask_link[i][j],i,j,mask_crc[i][j]);
    putchar('\n');
    discard(mask_bins,sizeof(mask_bins));
    discard(mask_link,sizeof(mask_link));
    discard(mask_crc,sizeof(mask_crc));
    confirmed_slots=0;
    full_report();''')
    # Remove chatty per-slot UART to avoid partial records. Keep summary outcomes.
    s=s[:s.index('static void report_slot(')]+s[s.index('static void read_mib('):]
    return once(s,'        report_slot(slot / 2, &r);','        confirmed_slots += arm && (r.confirmed & 8U);')

if __name__=='__main__':
    dest=Path(sys.argv[1]).resolve().parent
    if dest.parts[-3:]!=('apps','cell_scan','main'):raise ValueError('staging only')
    for n in ['sib_uper.h','sib_vectors.h','sib_schema.h','../banco_cfi/overlay/apps/cell_scan/main/cfi_iq_vectors.h']:
        shutil.copyfile(Path(__file__).parent/n,dest/Path(n).name)
    base.generate_app,base.generate_decoder=app,phy
    base.main()

