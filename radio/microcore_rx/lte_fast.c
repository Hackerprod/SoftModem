/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>

/* Resolves to the host export registered by bridge.c. */
extern int sm_rx_v1(int khz, int rounds, int fast);

/* Counts calls within this module image to make reload behavior observable. */
static unsigned s_calls;

/* Accepts: lte_fast <frequency_khz> <rounds> <fast|norm>. */
int main(int argc, char **argv)
{
    if (argc != 4) {
        printf("usage: lte_fast <frequency_khz> <rounds> <fast|norm>\n");
        return -EINVAL;
    }

    char *end = NULL;
    long khz = strtol(argv[1], &end, 10);
    if (!end || *end || khz < 1840000 || khz > 2780000) return -EINVAL;
    long rounds = strtol(argv[2], &end, 10);
    if (!end || *end || rounds < 1 || rounds > 6) return -EINVAL;

    int fast;
    if (argv[3][0] == 'f' && argv[3][1] == 'a' && argv[3][2] == 's' &&
        argv[3][3] == 't' && argv[3][4] == '\0') fast = 1;
    else if (argv[3][0] == 'n' && argv[3][1] == 'o' && argv[3][2] == 'r' &&
             argv[3][3] == 'm' && argv[3][4] == '\0') fast = 0;
    else return -EINVAL;

    ++s_calls;
    printf("lte_fast call=%u mode=%s\n", s_calls, fast ? "fast" : "norm");
    int rc = sm_rx_v1((int)khz, (int)rounds, fast);
    printf("lte_fast result=%d\n", rc);
    return rc;
}
