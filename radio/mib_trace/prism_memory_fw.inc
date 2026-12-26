/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Reutilizar anchors despues del ultimo lector y sin crear otra reserva. */
enum { PRISM_BYTES = TWIN_SLOTS * PRISM_ROW };
struct focal_observer focal_attempt;
static bool prism_active, prism_fault;
_Static_assert(CHAR_BIT == 8 && sizeof anchors == 1152 &&
               ANCHOR_CAL == 8 && PHASE_CAPACITY == 104 && TWIN_SLOTS == 96 &&
               PRISM_ROW == 12 && PRISM_BYTES == sizeof anchors &&
               (TWIN_SLOTS - 1) * PRISM_ROW + PRISM_ROW - 1 == 1151 &&
               PRISM_BYTES % _Alignof(uint32_t) == 0,
               "PRISM reserva de anclas");

/* Conservar solo la primera clase observada para cada calibracion. */
static void prism_diag_set(int i, unsigned code)
{
    if ((unsigned)i < ANCHOR_CAL && code && code <= PRISM_DIAG_CLOSE && g_x0 &&
        !twin_data()->reserved[i]) twin_data()->reserved[i] = (uint8_t)code;
}

/* Borrar antes de prestar memoria y cerrar incluso si falta una asignacion. */
static void prism_clear(void)
{
    if (prism_active) discard(&anchors, PRISM_BYTES);
    prism_active = false;
    discard(&focal_attempt, sizeof focal_attempt);
    focal_attempt.c_code = focal_attempt.d_code = focal_attempt.metrics_ready = 0;
    prism_fault = false;
}

/* Abrir una sola vez tras el fin de la busqueda y validar alineacion. */
static void prism_begin(void)
{
    const bool fresh = !prism_active && !prism_fault && !focal_attempt.state;
    prism_active = false;
    discard(&anchors, PRISM_BYTES);
    discard(&focal_attempt, sizeof focal_attempt);
    focal_attempt.c_code = focal_attempt.d_code = focal_attempt.metrics_ready = 0;
    prism_fault = !fresh || (uintptr_t)&anchors % _Alignof(uint32_t) != 0;
    if (g_x0) memset(twin_data()->reserved, 0, 8);
    prism_active = !prism_fault;
}

/* Verificar rangos por resta antes de devolver cualquier intervalo. */
static unsigned char *prism_slice(size_t offset, size_t length)
{
    if (!prism_active || !length || offset >= PRISM_BYTES ||
        length > PRISM_BYTES - offset) return NULL;
    return (unsigned char *)&anchors + offset;
}

/* Calcular el desplazamiento solo tras validar ambas coordenadas. */
static unsigned char *prism_slot(int t, int side)
{
    if ((unsigned)t >= TWIN_SLOTS || (unsigned)side >= 2) return NULL;
    return prism_slice((size_t)t * PRISM_ROW + (size_t)side * PRISM_MEASURE_BYTES,
                       PRISM_MEASURE_BYTES);
}

/* Cargar campos little endian sin accesos desalineados ni alias de tipos. */
static uint64_t prism_load48(const uint8_t value[PRISM_MEASURE_BYTES])
{
    uint64_t raw = 0;
    for (unsigned i = 0; i < PRISM_MEASURE_BYTES; i++) raw |= (uint64_t)value[i] << (8 * i);
    return raw;
}

static void prism_store48(uint8_t value[PRISM_MEASURE_BYTES], uint64_t raw)
{
    for (unsigned i = 0; i < PRISM_MEASURE_BYTES; i++) value[i] = (uint8_t)(raw >> (8 * i));
}

/* Conservar la validacion local original antes de integrar la medida nueva. */
static bool focal_valid(const uint8_t value[FOCAL_BYTES], int accepted)
{
    const unsigned flags = value[0], cfi = flags & 3U;
    int merit = value[1] | (value[2] << 8);
    if (merit >= 32768) merit -= 65536;
    const unsigned margin = value[3] | (value[4] << 8);
    return (flags & 0xf8U) == FOCAL_VALID && cfi &&
           (!accepted || cfi == (unsigned)accepted) &&
           merit >= -10000 && merit <= 10000 && margin <= 20000 &&
           (!(flags & FOCAL_TIE) || (cfi != 3 && !margin));
}

/* Validar el contrato completo antes de comparar o emitir una medida. */
static bool prism_valid(const uint8_t value[PRISM_MEASURE_BYTES], int accepted)
{
    const uint64_t raw = prism_load48(value);
    const unsigned cfi = (unsigned)(raw & 3U), tie = (unsigned)((raw >> 2) & 1U);
    const unsigned valid = (unsigned)((raw >> 3) & 1U);
    int merit = (int)((raw >> 4) & 0x7fffU);
    if (merit & 0x4000) merit -= 0x8000;
    const unsigned margin = (unsigned)((raw >> 19) & 0x7fffU);
    const unsigned d = (unsigned)((raw >> 34) & 0x7fU);
    const unsigned c = (unsigned)((raw >> 41) & 0x7fU);
    return !(raw >> 48) && valid && cfi && (!accepted || cfi == (unsigned)accepted) &&
           merit >= -10000 && merit <= 10000 && margin <= 20000 &&
           (d <= 122 || d == 127) && c <= 127 && (!tie || (cfi != 3 && !margin)) &&
           (d != 127 || (tie && cfi == 1 && merit == 0 && margin == 0));
}

/* Combinar la salida original de FOCAL con C y D sin cambiar la decision. */
static bool prism_pack(uint8_t out[PRISM_MEASURE_BYTES], const uint8_t focal[FOCAL_BYTES],
                       unsigned d, unsigned c)
{
    if (!out || !focal || d > 127 || c > 127 || (focal[0] & FOCAL_VALID) == 0) return false;
    const unsigned flags = focal[0], cfi = flags & 3U;
    int merit = focal[1] | (focal[2] << 8);
    if (merit >= 32768) merit -= 65536;
    const unsigned margin = focal[3] | (focal[4] << 8);
    if (!cfi || merit < -10000 || merit > 10000 || margin > 20000 ||
        (d > 122 && d != 127) ||
        ((flags & FOCAL_TIE) && (cfi == 3 || margin)) ||
        (d == 127 && (!(flags & FOCAL_TIE) || cfi != 1 || merit || margin)) ||
        (focal[0] & 0xf0U)) return false;
    const uint64_t raw = cfi | ((uint64_t)!!(flags & FOCAL_TIE) << 2) | (UINT64_C(1) << 3) |
        ((uint64_t)((uint16_t)merit & 0x7fffU) << 4) | ((uint64_t)margin << 19) |
        ((uint64_t)d << 34) | ((uint64_t)c << 41);
    prism_store48(out, raw);
    return true;
}

/* Prestar el slot solo durante SI; un fallo invalida F1 y conserva el resultado. */
static int prism_capture(int i, bool shadow, const uint32_t *words, int start,
                         uint8_t *payload, size_t capacity)
{
    static const uint8_t empty[PRISM_MEASURE_BYTES] = {0};
    unsigned char *slot = i >= ANCHOR_CAL && i < PHASE_CAPACITY ?
                          prism_slot(i - ANCHOR_CAL, shadow) : NULL;
    const bool ready = slot && phase_count == i + 1 && anchor_run && twin_active &&
                       !focal_attempt.state && !memcmp(slot, empty, sizeof empty);
    focal_attempt.state = ready ? FOCAL_ARMED : FOCAL_BAD;
    focal_attempt.metrics_ready = 0;
    const int len = esp_sdr_si_from_capture(words, burst_n, start, 5, payload, capacity);
    if (!ready || !prism_active || focal_attempt.state != FOCAL_DONE ||
        !focal_attempt.metrics_ready || len < 0 || (size_t)len > capacity ||
        !focal_valid(focal_attempt.value, si_used_cfi) ||
        !prism_pack(slot, focal_attempt.value, focal_attempt.d_code, focal_attempt.c_code)) {
        prism_fault = true;
    }
    discard(&focal_attempt, sizeof focal_attempt);
    return len;
}
