/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include <math.h>
static int16_t esp_sdr_rx_i(uint32_t w){return (int16_t)(w>>16);}
static int16_t esp_sdr_rx_q(uint32_t w){return (int16_t)w;}
#include "joint_cp.h"

/* Integer-spaced subcarriers preserve the phase of the fractional symbol lag. */
int main(void)
{
    static uint32_t samples[16380];
    int used;
    float rho;
    assert(joint_cp(samples,16380,300,25,&rho,&used)==25 && !used);
    for(int dc=0;dc<=1;dc++) for (int hz=-6000;hz<=6000;hz+=1000) {
        for(int i=0;i<16380;i++){
            double x=13,y=20;
            for(int k=-3;k<=3;k++){
                if (!dc && k==0) continue;
                double a=6.283185307179586*(hz+15000*k)*i/16e6;
                x+=800*cos(a);y+=800*sin(a);
            }
            samples[i]=((uint32_t)(uint16_t)lround(x)<<16)|(uint16_t)lround(y);
        }
        float value=joint_cp(samples,16380,300,0,&rho,&used);
        /* The center tone biases the finite-buffer DC estimate. Report both cases. */
        assert(used && rho>0.95f);
        printf("center=%d hz=%d error=%.3f\n",dc,hz,value-hz);
        if(!dc) assert(fabs(value-hz)<5);
        else assert(fabs(value-hz)<10);
        assert(joint_cp(samples,8000,300,20,&rho,&used)==20 && !used);
    }
    puts("PASS prefix sign, fractional lag, DC, bounds and empty signal");
}
