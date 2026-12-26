/* Synthetic clock tests only. Both histories receive exactly the same input
 * trajectory except for the scheduled missing references on one history. */
#include <assert.h>
#include <stdio.h>
#include "../adapt_clock.h"

typedef struct {
    adapt_clock_t clock;
    int updates, skipped, accepted, previous_small;
    int first_accepted, reconverged, last_before, first_after;
    double first_error, peak_error, final_error;
} trial_t;

static void observe(trial_t *trial,int sec,double phase,int suppress)
{
    if (suppress && sec>=60 && sec<120) {
        trial->skipped++;
        return;
    }
    double error=phase-adapt_predict(&trial->clock,sec);
    trial->updates++;
    if (sec<60) trial->last_before=sec;
    if (sec>=120) {
        /* Score strictly before the update. Use two post-gap opportunities. */
        if (!trial->first_after) {
            trial->first_after=sec;
            trial->first_error=error;
        }
        if (fabs(error)>trial->peak_error) trial->peak_error=fabs(error);
        trial->final_error=error;
        int small=fabs(error)<2.0;
        if (!trial->reconverged && small && trial->previous_small)
            trial->reconverged=sec;
        trial->previous_small=small;
    }
    int kept=adapt_update(&trial->clock,sec,phase);
    if (sec>=120 && kept) {
        trial->accepted++;
        if (!trial->first_accepted) trial->first_accepted=sec;
    }
}

static void report(const trial_t *t,int seed,int step,int suppressed)
{
    assert(t->last_before==58 && t->first_after==121);
    assert(t->skipped==(suppressed?24:0) && t->updates+t->skipped==72);
    printf("%d,%d,%d,%d,%d,%d,%d,%d,%d,%d,%.10g,%.10g,%.10g,%.10g\n",
           seed,step,suppressed,t->skipped,t->updates,t->last_before,t->first_after,
           t->accepted,t->first_accepted,t->reconverged,t->first_error,t->peak_error,
           t->final_error,t->clock.ppb);
}

int main(void)
{
    /* A continuous piecewise-linear phase. Changes at second 60 span a
     * constant control, two moderate steps and a larger gate stress case. */
    const int steps[]={0,1000,2500,4000};
    printf("seed_ppb,step_ppb,suppressed,missing,updates,last_before,first_after,accepted_after,first_accepted,reconverged,error121_us,max_abs_after_us,last_error_us,final_ppb\n");
    for (int sign=-1;sign<=1;sign+=2) {
        for (size_t i=0;i<sizeof(steps)/sizeof(steps[0]);i++) {
            trial_t trials[2]={0};
            int seed=sign*9100,step=sign*steps[i];
            for (int j=0;j<2;j++) adapt_init(&trials[j].clock,seed);
            for (int sec=1;sec<=180;sec++) {
                if (sec%5!=1 && sec%5!=3) continue;
                double phase=(seed*sec+step*(sec>60?sec-60:0))/1000.0;
                for (int j=0;j<2;j++) observe(&trials[j],sec,phase,j);
            }
            for (int j=0;j<2;j++) report(&trials[j],seed,step,j);
        }
    }
    return 0;
}
