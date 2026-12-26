/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Este contrato es comun a SI y a su observador. No contiene direcciones. */
enum solo_origin { SOLO_UNKNOWN = 0, SOLO_OWN = 1, SOLO_ARENA = 2 };

enum solo_fault {
    SOLO_PRIMARY = 1,
    SOLO_PAIR = 2,
    SOLO_ARGS = 3,
    SOLO_BUSY = 4,
    SOLO_ACTIVE = 5,
    SOLO_INPUT = 6,
    SOLO_DECODER = 7,
    SOLO_ORIGIN = 8,
    SOLO_TURBO = 9,
    SOLO_RESTORE = 10,
    SOLO_VALIDATION = 11,
    SOLO_IDENTITY = 12,
    SOLO_DURATION = 13
};

/* El limite coincide con JOIN y con previous en pdsch_turbo. */
enum { SOLO_MAX_BYTES = 128 };
unsigned *sib_pair_llr(int16_t *demi, int k, int rv, enum solo_origin origin);
int solo_decode(int16_t *llr, int k, uint8_t *out, size_t capacity,
                enum solo_origin primary, enum solo_origin *shadow);
