/* SPDX-License-Identifier: AGPL-3.0-or-later */
#ifndef SKYNET_EARLY_PHY_TYPES_INC
#define SKYNET_EARLY_PHY_TYPES_INC
#include <stdint.h>
#include <stdbool.h>
struct early_witness {
    uint32_t digest;
    unsigned components, status;
    uint16_t de, dm, i04;
};
void early_open(bool treated);
bool early_close(struct early_witness *result, bool grant);
#endif
