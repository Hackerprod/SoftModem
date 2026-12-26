/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Mantener los nueve indicadores de GAIN en sus posiciones originales. */
enum {
    TWIN_PREFIX = 1U << 9, TWIN_PREFIX2 = 1U << 10, TWIN_UPER2 = 1U << 11,
    TWIN_ARENA = 1U << 12, TWIN_COMPARE = 1U << 13, TWIN_SAME = 1U << 14,
    TWIN_IDENTITY = 1U << 15,
    TWIN_MAX_K = 8 * SOLO_MAX_BYTES,
    TWIN_NCB = 3 * 32 * ((TWIN_MAX_K + 4 + 31) / 32),
    TWIN_END = 9, TWIN_FAULT = 10
};
_Static_assert(TWIN_NCB == 3168 && TWIN_MAX_K == 1024 &&
               (GAIN_MASK | TWIN_PREFIX | TWIN_PREFIX2 | TWIN_UPER2 |
                TWIN_ARENA | TWIN_COMPARE | TWIN_SAME | TWIN_IDENTITY) == UINT16_MAX,
               "TWIN contrato comun");
int16_t *twin_buffer(bool *identity);
bool twin_inputs(int k, int rv, bool equal);
