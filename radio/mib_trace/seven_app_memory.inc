/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Veinticuatro octetos guardan los 96 estados de dos bits. */
static uint8_t seven_state_bits[24];
_Static_assert(sizeof seven_state_bits == 24, "SEVEN estados empaquetados");

/* Escribir solo los dos bits del estado PH correspondiente. */
static void seven_state_set(unsigned index, unsigned state)
{
    if (index >= 96 || state > 3) return;
    const unsigned shift = 2U * (index & 3U);
    const unsigned byte = index >> 2;
    seven_state_bits[byte] = (uint8_t)((seven_state_bits[byte] & ~(3U << shift)) |
                                      (state << shift));
}

/* Leer un estado empaquetado sin exponer el resto de la sesion. */
static unsigned seven_state_get(unsigned index)
{
    if (index >= 96) return 0;
    return (seven_state_bits[index >> 2] >> (2U * (index & 3U))) & 3U;
}
