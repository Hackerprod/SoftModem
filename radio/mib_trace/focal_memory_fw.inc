/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Las dos rutas usan posiciones logicas fijas, sin referencias a los bancos PHY.
 * Solo se accede por octetos. Las medidas impares no estan alineadas a 16 bits. */
_Alignas(uint32_t) static uint8_t focal_points[TWIN_SLOTS][2][FOCAL_BYTES];
struct focal_observer focal_attempt;
static bool focal_fault;
_Static_assert(ANCHOR_CAL == 8 && PHASE_CAPACITY == 104 && sizeof focal_points == 960 &&
               sizeof focal_points[0] == 10 && sizeof focal_attempt.value == 5 &&
               sizeof focal_points % _Alignof(uint32_t) == 0, "FOCAL reserva estatica");

static void focal_clear(void)
{
    discard(focal_points, sizeof focal_points);
    discard(&focal_attempt, sizeof focal_attempt);
    focal_fault = false;
}

/* Una asignacion vincula el CFI aceptado. Una ausencia nunca impone la mascara. */
static bool focal_valid(const uint8_t value[FOCAL_BYTES], int accepted)
{
    const unsigned flags = value[0], cfi = flags & 3U;
    int merit = value[1] | (value[2] << 8);
    if (merit >= 32768) merit -= 65536;
    const unsigned margin = value[3] | (value[4] << 8);
    return (flags & 0xf8U) == FOCAL_VALID && cfi && (!accepted || cfi == (unsigned)accepted) &&
           merit >= -10000 && merit <= 10000 && margin <= 20000 &&
           (!(flags & FOCAL_TIE) || (cfi != 3 && !margin));
}

/* Activar una vez por primaria y cerrar antes de cualquier mascara o sondeo.
 * Un fallo invalida F1 sin cambiar el resultado entregado al receptor. */
static int focal_capture(int i, bool shadow, const uint32_t *words, int start,
                         uint8_t *payload, size_t capacity)
{
    static const uint8_t empty[FOCAL_BYTES] = {0};
    uint8_t *slot = i >= ANCHOR_CAL && i < PHASE_CAPACITY ?
                    focal_points[i - ANCHOR_CAL][shadow] : NULL;
    const bool ready = slot && phase_count == i + 1 && anchor_run && twin_active &&
                       !focal_attempt.state && !memcmp(slot, empty, sizeof empty) &&
                       !((uintptr_t)focal_points % _Alignof(uint32_t));
    focal_attempt.state = ready ? FOCAL_ARMED : FOCAL_BAD;
    const int len = esp_sdr_si_from_capture(words, burst_n, start, 5, payload, capacity);
    if (!ready || focal_attempt.state != FOCAL_DONE || len < 0 || (size_t)len > capacity ||
        !focal_valid(focal_attempt.value, si_used_cfi)) {
        focal_fault = true;
    } else {
        memcpy(slot, focal_attempt.value, FOCAL_BYTES);
    }
    discard(&focal_attempt, sizeof focal_attempt);
    return len;
}
