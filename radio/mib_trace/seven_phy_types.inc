/* SPDX-License-Identifier: AGPL-3.0-or-later */
#ifndef SEVEN_PHY_TYPES_INC
#define SEVEN_PHY_TYPES_INC
#include <stdbool.h>
#include <stdint.h>
struct seven_witness { uint32_t digest; unsigned components; unsigned status; };
void seven_open(bool treated);
bool seven_close(struct seven_witness *result, bool grant);
#endif
