/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>

/* Resolves to the host export registered by bridge.c. */
extern int sm_drift_v1(int khz, int rounds, int delay_ms);

/* Accepts: lte_drift <frequency_khz> <rounds> <delay_ms>, with -1 selecting sweep. */
int main(int argc, char **argv)
{
    if (argc != 4) {
        printf("usage: lte_drift <frequency_khz> <rounds> <delay_ms|-1>\n");
        return -EINVAL;
    }

    char *end = NULL;
    long khz = strtol(argv[1], &end, 10);
    if (!end || *end || khz < 1840000 || khz > 2780000) return -EINVAL;

    long rounds = strtol(argv[2], &end, 10);
    if (!end || *end || rounds < 1 || rounds > 6) return -EINVAL;

    long delay_ms = strtol(argv[3], &end, 10);
    if (!end || *end || delay_ms < -1 || delay_ms > 7000) return -EINVAL;

    printf("lte_drift mode=%s delay_ms=%ld\n", delay_ms < 0 ? "sweep" : "delay", delay_ms);
    int rc = sm_drift_v1((int)khz, (int)rounds, (int)delay_ms);
    printf("lte_drift result=%d\n", rc);
    return rc;
}
