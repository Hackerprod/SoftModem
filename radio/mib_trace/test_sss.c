/* Host-only synthetic broadcast controls. No SDR, transmit or device calls. */
#define _USE_MATH_DEFINES
#include <math.h>
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/* The known synthetic position bypasses FFT search. Fail if that path is reached. */
#define aligned_alloc(alignment,bytes) malloc(bytes)
#include "pss.c"
void fft1024_fwd(float *data) { (void)data; abort(); }
#include "sss_diag.h"
enum { sample_count=16384, position=450, raw_peak=position*16+15 };
static uint32_t a[sample_count],b[sample_count];
static float x[2048],y[2048];

/* Mix in decimated memory only. The common PSS stays at fixed amplitude. */
static int generate(int pci, int rival, int sf, float noise, float mix)
{
    uint32_t seed=739;
    cs_synth_words(a,sample_count,raw_peak,pci,sf,0,80,noise,&seed);
    cs_synth_words(b,sample_count,raw_peak,rival,sf,0,80,noise,&seed);
    int n=cs_decimate(a,sample_count,0,x);
    assert(n==cs_decimate(b,sample_count,0,y));
    for(int k=0;k<2*n;k++) x[k]=x[k]*(1-mix)+y[k]*mix;
    return n;
}
/* Compare all detector arms against a clean signal, a rival and noise. */
int main(void)
{
    for(int t=0;t<12;t++){
        int pci=45;
        int n=generate(pci, 105, t==3, t==2 ? 300.0f : (t>=6 ? 50.0f+25.0f*(t-6) : 0.0f), t==1 ? 0.5f : 0);
        if(t==4) memset(x,0,sizeof(x));
        struct pss_cand p={.nid2=pci%3,.pos=position};
        struct sss_hit hit={0};
        struct sss_row row={0};
        sss_detect(x,n,&p,&hit);
        sss_compare(x,n,&p,pci/3,t==5 ? 1 : position,&hit,&row);
        assert(row.eq);
        printf("case %d",t);
        for(int k=0;k<4;k++){
            struct sss_summary r=row.arm[k];
            printf(" %d/%d f%u m%u",r.max,r.sec,r.flags,r.mask);
        }
        puts("");
        if(t==0) assert(row.arm[0].flags==3 && row.arm[1].flags==3 && row.arm[0].rank==1 && row.arm[2].flags!=3);
        if(t==1) assert((row.arm[0].flags&3)==1);
        if(t==2) assert((row.arm[0].flags&3)==0);
        if(t==3) assert(row.arm[0].flags&128);
        if(t==4) assert(!row.arm[0].mask && (row.arm[0].flags&4));
        if(t==5) assert(row.arm[3].flags&16);
        if(t==11) assert((row.arm[0].flags&3)==2);
    }
    return 0;
}
