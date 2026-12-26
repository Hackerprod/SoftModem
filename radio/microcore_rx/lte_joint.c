/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>

/* Resolves to the host export registered by bridge.c. */
extern int sm_joint_v1(int khz, int rounds, int ppb, int segment);

/* Accepts: lte_joint <frequency_khz> <rounds> <ppb> <segment>. */
int main(int argc, char **argv)
{
    static int active;
    static int cookie_khz, cookie_rounds, cookie_ppb, next_segment;
    long khz, rounds, ppb, segment;
    char *end = NULL;

    if (argc != 5) {
        active = 0;
        printf("usage: lte_joint <frequency_khz> <rounds> <ppb> <segment>\n");
        return -EINVAL;
    }

    khz = strtol(argv[1], &end, 10);
    if (!end || *end || khz < 1840000 || khz > 2780000) goto invalid;
    rounds = strtol(argv[2], &end, 10);
    if (!end || *end || rounds < 1 || rounds > 6) goto invalid;
    ppb = strtol(argv[3], &end, 10);
    if (!end || *end || ppb < -30000 || ppb > 30000) goto invalid;
    segment = strtol(argv[4], &end, 10);
    if (!end || *end || segment < 1 || segment > 3) goto invalid;

    if (segment == 1) {
        active = 1;
        cookie_khz = (int)khz;
        cookie_rounds = (int)rounds;
        cookie_ppb = (int)ppb;
        next_segment = 2;
    } else if (!active || segment != next_segment ||
               khz != cookie_khz || rounds != cookie_rounds || ppb != cookie_ppb) {
        goto invalid;
    } else {
        ++next_segment;
    }

    int rc = sm_joint_v1((int)khz, (int)rounds, (int)ppb, (int)segment);
    if (rc != 0 || segment == 3) active = 0;
    printf("lte_joint segment=%ld result=%d\n", segment, rc);
    return rc;

invalid:
    active = 0;
    return -EINVAL;
}
