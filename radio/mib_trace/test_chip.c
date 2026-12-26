/* Host control for the S3 clock conversion, consistency and calibration gates. */
#include <assert.h>
#include <math.h>
#include <stdint.h>
#include <stdbool.h>
#include <limits.h>
#include <stdio.h>
#include "chip_clock.h"
int main(void)
{
    uint64_t start = 4300000000ULL;
    /* Trigger displacement and peak displacement must cancel exactly once. */
    assert(chip_predict(start,7000,1020,start+11*2400000-4800,7320)==7);
    assert(chip_predict(start,7320,1020,start+11*2400000+4800,7000)==7);
    assert(chip_predict(start,7000,1020,start+11*2400000+4800,7320)<0);
    assert(chip_predict(start,7000,1020,start,7000)<0);
    assert(chip_predict(start,7000,1020,start+2400000*5,7000)==1);
    assert(chip_project(start,11,2400000.0,start+11*2400000-4800)==307);
    assert(chip_project(start,11,2400000.0-15.625,start+11*2400000-4800)==296);
    float hz[30], estimate;
    int used;
    for(int i=0;i<30;i++) hz[i]=-125.0f;
    assert(!chip_estimate(hz,17,2165000,&estimate,&used));
    assert(chip_estimate(hz,18,2165000,&estimate,&used) && used==18 && estimate==-125.0f);
    hz[8]=8000;
    assert(!chip_estimate(hz,18,2165000,&estimate,&used));
    assert(chip_estimate(hz,24,2165000,&estimate,&used) && used==23 && estimate==-125.0f);
    for(int i=18;i<24;i++) hz[i]=280;
    assert(!chip_estimate(hz,24,2165000,&estimate,&used));
    /* Data loss, stale clocks and nonfinite measurements cannot authorize a correction. */
    assert(chip_predict(start,7000,1,start+UINT64_C(2400000001),7000)<0);
    assert(chip_predict(start,7000,1024,start+2400000,7000)<0);
    assert(chip_project(start,0,2400000,start+1)==INT_MIN);
    assert(chip_project(start,11,NAN,start+1)==INT_MIN);
    for(int i=0;i<24;i++) hz[i]=100.0f;
    hz[3]=NAN;
    assert(!chip_estimate(hz,24,2165000,&estimate,&used));
    hz[3]=100.0f;
    assert(!chip_estimate(hz,25,2165000,&estimate,&used));
    for(int i=0;i<24;i++) hz[i]=i%2 ? -60.0f : 60.0f;
    assert(chip_estimate(hz,24,2165000,&estimate,&used) && estimate==0 && used==24);
    puts("PASS clock and frequency controls");
    return 0;
}
