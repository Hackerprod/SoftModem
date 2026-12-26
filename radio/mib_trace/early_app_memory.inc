/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Guardar estados; las cuatro medidas ocupan los slots PRISM existentes. */
static uint8_t early_state_bits[24];
_Static_assert(sizeof early_state_bits == 24, "EARLY estados empaquetados");

/* Escribir solo los dos bits del estado PH correspondiente. */
static void early_state_set(unsigned index, unsigned state)
{
    if (index >= TWIN_SLOTS || state > 3) return;
    const unsigned shift = 2U * (index & 3U);
    const unsigned byte = index >> 2;
    early_state_bits[byte] = (uint8_t)((early_state_bits[byte] & ~(3U << shift)) |
                                       (state << shift));
}

/* Leer un estado empaquetado sin exponer el resto de la sesion. */
static unsigned early_state_get(unsigned index)
{
    if (index >= TWIN_SLOTS) return 0;
    return (early_state_bits[index >> 2] >> (2U * (index & 3U))) & 3U;
}

/* Iniciar cada par como no asignado; solo una asignacion valida lo reemplaza. */
static void early_memory_begin(void)
{
    memset(early_state_bits, 0, sizeof early_state_bits);
}
