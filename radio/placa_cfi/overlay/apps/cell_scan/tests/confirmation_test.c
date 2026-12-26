/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Desktop regression for independent captures, skipped frames and reserved fields. */
#include <assert.h>
#include <stdio.h>
#include "confirmation.h"

int main(void)
{
    struct observation a = {7, {1, 50, 0, 2, 1022, 2}};
    struct observation b = a;
    assert(!coherent(&a, &b));
    b.frame += 3;
    b.mib.sfn = 1;
    assert(coherent(&a, &b));
    assert(!coherent(&b, &a));
    b.mib.sfn++;
    assert(!coherent(&a, &b));
    b.mib.sfn--;
    b.mib.phich_ext = 1;
    assert(!coherent(&a, &b));
    b.mib.phich_ext = 0;
    b.mib.phich_res = 3;
    assert(!coherent(&a, &b));
    b.mib.phich_res = 2;
    b.mib.ports = 4;
    assert(!coherent(&a, &b));
    b.mib.ports = 2;
    b.mib.nprb = 75;
    assert(!coherent(&a, &b));
    b.mib.nprb = -1;
    assert(!usable(&b.mib));
    b.mib.nprb = 50;
    b.mib.ok = 0;
    assert(!coherent(&a, &b));
    puts("PASS confirmation");
    return 0;
}
