/* Host test reusing the known synthetic positions and previous shadow calculations. */
#define main prior_checks
#include "test_sss.c"
#undef main
#include "track_diag.h"

int main(void)
{
    assert(prior_checks()==0);
    int cases=0;
    for(int root=0;root<3;root++) for(int t=0;t<12;t++){
        int pci=45+root;
        int n=generate(pci,105+root,t==3,t==2 ? 300.0f : (t>=6 ? 50.0f+25.0f*(t-6) : 0.0f),t==1 ? 0.5f : 0);
        if(t==4) memset(x,0,sizeof(x));
        struct pss_cand p={.nid2=root,.pos=t==5 ? 1 : position};
        struct sss_hit original={0},pair[2]={0};
        struct sss_row row={0};
        sss_detect(x,n,&p,&original);
        sss_compare(x,n,&p,pci/3,p.pos,&original,&row);
        track_detect(x,n,&p,pair);
        for(int i=0;i<2;i++){
            struct sss_hit h=pair[i];
            assert(fabs(h.metric*1e6-row.arm[i].max)<2);
            assert(fabs(h.second*1e6-row.arm[i].sec)<2);
            if(h.metric>0){
                unsigned flags=(h.metric>=CS_SSS_MIN) | ((h.metric>=1.8f*h.second)<<1) |
                    ((h.nid1!=pci/3)<<5) | ((h.layout!=CS_FDD_NORMAL)<<6) | ((h.sf!=0)<<7);
                assert(flags==(row.arm[i].flags&227));
            }
        }
        cases++;
    }
    printf("PASS %d paired score controls\n",cases);
    return 0;
}
