/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>

/* Resolves to the host export registered by bridge.c. */
extern int sm_adapt_v1(int khz, int rounds, int ppb, int gap);

/* Accepts: lte_adapt <frequency_khz> <rounds> <ppb>. */
int main(int argc, char **argv)
{
    if (argc != 5) {
        printf("usage: lte_adapt <frequency_khz> <rounds> <ppb> <gap:0|1>\n");
        return -EINVAL;
    }

    char *end = NULL;
    long khz = strtol(argv[1], &end, 10);
    if (!end || *end || khz < 1840000 || khz > 2780000) return -EINVAL;

    long rounds = strtol(argv[2], &end, 10);
    if (!end || *end || rounds < 1 || rounds > 6) return -EINVAL;

    long ppb = strtol(argv[3], &end, 10);
    if (!end || end == argv[3] || *end || ppb < -30000 || ppb > 30000) return -EINVAL;

    if ((argv[4][0]!='0' && argv[4][0]!='1') || argv[4][1]) return -EINVAL;
    int rc = sm_adapt_v1((int)khz, (int)rounds, (int)ppb, argv[4][0]-'0');
    printf("lte_adapt result=%d\n", rc);
    return rc;
}
