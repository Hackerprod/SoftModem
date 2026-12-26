/* Reuse the PC FFT shim. The synthetic bursts never leave host memory. */
#define main reference_main
#define BURST 16380
#include "../../contraste_sf5/banco.c"
#undef main

/* Compare local nominal metrics to the unmodified global detector on clean SF0. */
int main(void) {
    static uint32_t w[BURST];
    static float x[2][2048];
    uint32_t seed = 12345;
    int same=0, clean=0, multi=0, wrong=0; if (pss_init()) return 1;
    for (int i=0; i<30; i++) {
        int sf = i<18 ? 0 : 5;
        float noise = i<12 || i>=18 ? 30 : 150;
        cs_synth_words(w,BURST,7200+i*3,(i*17)%504,sf,((i%3)-1)*20000.0f,60,noise,&seed);
        int a=cs_decimate(w,BURST,0,x[0]), b=cs_decimate(w,BURST,CS_DEC/2,x[1]);
        struct pss_hit h;
        pss_search(x[0],a,CS_SHIFTS_WIDE,&h);
        struct pss_cand one[CS_PSS_CANDS]={0};
        one[0]=h.cand[h.best][0];
        struct cs_ident id={0};
        int rc=cs_identify(x[0],a,x[1],b,one,&id);
        printf("REF %d %d %d %.6f\n",i,rc,id.sss.sf,id.sss.metric);
        struct sss_local_diag d;
        sss_local_sf0_diag(x[id.half],id.half?b:a,&id.pss,&d);
        printf("LOCAL %.6f %.6f %.6f\n",d.metric[4],d.second[4],d.negative[4]);
        /* Separate the coarse peak selection from the scoring calculation. */
        if (id.sss.sf==0 && id.sss.layout==CS_FDD_NORMAL && id.sss.metric>0) {
            if(fabsf(id.sss.metric-d.metric[4])>1e-5f) return 2;
            same++;
        }
        if(i<12 || i>=18) {
            clean+=rc==2 && id.sss.sf==sf && id.pci==(i*17)%504;
            wrong+=sf==5 && d.metric[4]>=CS_SSS_MIN && d.metric[4]>=1.8f*d.second[4];
            struct cs_ident best={0};
            for(int r=0;r<3;r++) {
                struct cs_ident test={0};
                if(h.cand[r][0].metric>=CS_PSS_MIN && cs_identify(x[0],a,x[1],b,h.cand[r],&test)==2 &&
                   test.sss.metric>best.sss.metric) best=test;
            }
            multi+=best.sss.metric>0 && best.sss.sf==sf && best.pci==(i*17)%504;
        }
    }
    printf("matched_scores=%d single_clean=%d multi_clean=%d wrong_half=%d\n",same,clean,multi,wrong);
    if(!same || !clean || wrong || multi<clean) return 3;
    /* Missing data cannot count as weak evidence. */
    struct pss_cand p={.pos=400,.nid2=0};
    struct sss_local_diag empty;
    memset(x,0,sizeof(x));
    sss_local_sf0_diag(x[0],1023,&p,&empty);
    if (empty.metric[4]>=0 || empty.negative[4]>=0 || empty.norm_metric>=0) return 4;
    p.pos=10;
    sss_local_sf0_diag(x[0],25,&p,&empty);
    if (empty.metric[4]>=0 || empty.negative[4]>=0 || empty.norm_metric>=0) return 5;
    puts("PASS");
    return 0;
}



