/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include "joint_filter.h"
#include <assert.h>
#include <stdio.h>
int main(void)
{
    joint_t j;
    joint_init(&j,100);
    assert(joint_update(&j,1,500,1));
    assert(j.slow==100 && fabs(j.phase-0.1)<1e-6);
    assert(!joint_update(&j,1,100,0));
    assert(!joint_update(&j,2,NAN,0));
    assert(!joint_update(&j,2,8000,0));
    assert(joint_update(&j,3,1100,0));
    assert(j.slow==150 && j.fast==100);
    assert(joint_update(&j,6,7000,0));
    assert(fabs(j.fast-(100+1000*(1-exp(-0.6))))<1e-6);
    for(int n=7;n<=180;n++) assert(joint_update(&j,n,-900,0));
    assert(fabs(j.fast+900)<0.01 && fabs(j.phase)<1e-6);
    assert(j.count==177);
    puts("PASS sign, absolute observation, deadband, median, elapsed time and negative convergence");
}
