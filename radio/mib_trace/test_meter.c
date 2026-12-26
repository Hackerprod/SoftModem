/* Synthetic tones at integer subcarrier offsets plus a known CFO. */
#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <math.h>
static int16_t esp_sdr_rx_i(uint32_t w){return (int16_t)((int32_t)(w<<12)>>22);}
static int16_t esp_sdr_rx_q(uint32_t w){return (int16_t)((int32_t)(w<<22)>>22);}
#include "cp_meter.h"
static uint32_t data[16000];
int main(void){
    assert(!measure_cp(data,16000,300).ok);
    assert(!measure_cp(data,12000,300).ok);
    double cases[]={0,150,-300,2840,-6511,7450,8300,-9400};
    for(int k=0;k<8;k++){
        for(int j=0;j<16000;j++){
            double t=6.283185307179586*j/16e6;
            double f=cases[k];
            int i=30+(int)lround(175*cos((f+375000)*t)+190*cos((f-675000)*t));
            int q=-40+(int)lround(175*sin((f+375000)*t)+190*sin((f-675000)*t));
            data[j]=((i&1023)<<10)|(q&1023);
        }
        cp_estimate r=measure_cp(data,16000,291);
        assert(r.ok && fabs(remainder(r.hz-cases[k],15000))<3);
        printf("%.0f %.2f %.3f\n",cases[k],r.hz,r.quality);
    }
    uint32_t x=12;
    for(int j=0;j<16000;j++){x=1664525u*x+1013904223u; data[j]=x>>8;}
    assert(!measure_cp(data,16000,291).ok);
    puts("PASS");
}
