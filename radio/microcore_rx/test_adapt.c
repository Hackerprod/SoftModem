/* Exercise the same estimator used by the receiver with synthetic timing errors. */
#include <assert.h>
#include <stdio.h>
#include "adapt_clock.h"
#include "cell_search.h"
#include "adapt_gate.h"

int main(void)
{
    adapt_clock_t c;
    adapt_init(&c,-8400);
    assert(fabs(adapt_predict(&c,10)+84)<0.001);
    assert(!adapt_update(&c,1,NAN));
    assert(!adapt_update(&c,1,90));
    for (int sec=1;sec<=70;sec+=2) {
        if (sec>=21 && sec<41) continue;
        double phase=-8.5*sec-0.005*sec*sec;
        assert(adapt_update(&c,sec,phase));
        assert(!adapt_update(&c,sec,phase));
        double predicted=adapt_predict(&c,sec+1);
        assert(!adapt_update(&c,sec+1,predicted+50));
        assert(predicted==adapt_predict(&c,sec+1));
    }
    assert(fabs(adapt_predict(&c,70)+619.5)<1);
    /* Verify candidate selection before the two-observation check. */
    struct sss_global_diag gd={0};
    struct cs_ident candidate={0};
    gd.winner[1].pci=7;
    gd.winner[1].sss.layout=CS_FDD_NORMAL;
    gd.winner[1].sss.metric=0.3f;
    gd.winner[1].sss.second=0.1f;
    gd.winner[1].pss.metric=0.5f;
    assert(adapt_candidate(&gd,7,&candidate)==1);
    assert(adapt_candidate(&gd,8,&candidate)==0);
    gd.selected[1]=gd.winner[1];
    gd.selected[1].sss.metric=0.6f;
    gd.selected[1].sss.sf=5;
    assert(adapt_candidate(&gd,7,&candidate)==-1);
    gd.selected[1].sss.sf=0;
    gd.accepted[1]=true;
    assert(adapt_candidate(&gd,8,&candidate)==-1);
    assert(adapt_candidate(&gd,7,&candidate)==2);
    printf("PASS gap, slew, outliers, duplicate, finite, extrapolation %.3f\n",adapt_predict(&c,70));
    return 0;
}
