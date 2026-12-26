/* Reuse the PC FFT shim. The synthetic bursts never leave host memory. */
#define main reference_main
#define BURST 16380
#include "../../contraste_sf5/banco.c"
#undef main

/* Check the parallel detector against the original candidate hierarchy. */
int main(void) {
    static uint32_t w[BURST];
    static float x[2][2048];
    uint32_t seed = 12345;
    int clean=0, negatives=0, norm=0, raw=0;
    if (pss_init()) return 1;
    for (int i=0; i<54; i++) {
        int sf = i<18 ? 0 : 5;
        float noise = i>=30 ? 90 : (i<12 || i>=18 ? 30 : 150);
        cs_synth_words(w,BURST,7200+i*3,(i*17)%504,sf,((i%3)-1)*20000.0f,i<30 ? 60 : 0,noise,&seed);
        int a=cs_decimate(w,BURST,0,x[0]), b=cs_decimate(w,BURST,CS_DEC/2,x[1]);
        struct pss_hit h;
        pss_search(x[0],a,CS_SHIFTS_WIDE,&h);
        struct cs_ident raw_best={0},best={0};
        for(int r=0;r<3;r++) {
            struct cs_ident test={0};
            if(h.cand[r][0].metric<CS_PSS_MIN) continue;
            int rc=cs_identify(x[0],a,x[1],b,h.cand[r],&test);
            if(test.sss.metric>raw_best.sss.metric) raw_best=test;
            if(rc==2 && test.sss.layout==CS_FDD_NORMAL && test.pss.metric>=CS_PSS_MIN &&
               fabsf(test.pss.cfo_hz)<=50000 && test.sss.metric>best.sss.metric) best=test;
        }
        struct sss_global_diag d;
        sss_global_detect(x[0],a,x[1],b,&h,&d);
        struct cs_ident rep=d.winner[0];
        if(fabsf(rep.sss.metric-raw_best.sss.metric)>1e-5f ||
           fabsf(rep.sss.second-raw_best.sss.second)>1e-5f ||
           rep.pci!=raw_best.pci || rep.sss.sf!=raw_best.sss.sf ||
           rep.sss.layout!=raw_best.sss.layout || rep.pss.pos!=raw_best.pss.pos ||
           rep.half!=raw_best.half || !!d.accepted[0]!=(best.sss.metric>0 && best.sss.sf==0)) {
            printf("Mismatch at %d\n",i);
            return 2;
        }
        for(int j=0;j<4;j++) {
            struct cs_ident v=d.selected[j];
            if(d.accepted[j] && (v.sss.sf!=0 || v.sss.layout!=CS_FDD_NORMAL ||
               v.sss.metric<CS_SSS_MIN || v.sss.metric<1.8f*v.sss.second ||
               v.pss.metric<CS_PSS_MIN || fabsf(v.pss.cfo_hz)>50000)) return 5;
        }
        if(d.accepted[0] && (d.selected[0].pci!=best.pci || d.selected[0].pss.pos!=best.pss.pos)) return 6;
        if(i>=30 && (d.accepted[0] || d.accepted[1])) return 4;
        if(i<12 || (i>=18 && i<30)) clean+=best.sss.metric>0 && best.sss.sf==sf && best.pci==(i*17)%504;
        negatives+=d.accepted[2]+d.accepted[3];
        norm+=d.accepted[1];
        raw+=d.accepted[0];
    }
    printf("matches=54 noise_only=24 clean=%d permuted=%d SF0_raw=%d SF0_norm=%d\n",clean,negatives,raw,norm);
    if(clean!=24 || negatives) return 3;
    puts("PASS");
    return 0;
}

