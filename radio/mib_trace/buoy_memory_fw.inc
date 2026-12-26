/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Tras la seleccion el receptor conserva el grupo por valor. Solo read_cfi
 * puede prestar la parte inicial de anchors al observador de FOCAL. */
enum { BUOY_ROW = 2 * FOCAL_BYTES, BUOY_BYTES = TWIN_SLOTS * BUOY_ROW };
struct focal_observer focal_attempt;
static bool focal_fault, buoy_active;
_Static_assert(CHAR_BIT == 8 && ANCHOR_CAPACITY == 72 && sizeof(anchor_t) == 16 &&
               sizeof anchors == 1152 && _Alignof(anchor_t) >= _Alignof(uint32_t),
               "BUOY reserva de adquisicion");
_Static_assert(ANCHOR_CAL == 8 && PHASE_CAPACITY == 104 && TWIN_SLOTS == 96 &&
               sizeof focal_attempt.value == 5 && BUOY_ROW == 10 && BUOY_BYTES == 960 &&
               BUOY_BYTES <= sizeof anchors && BUOY_BYTES % _Alignof(uint32_t) == 0 &&
               (TWIN_SLOTS - 1) * BUOY_ROW + FOCAL_BYTES + (FOCAL_BYTES - 1) == 959,
               "BUOY limites de las dos medidas por fila");

/* No tocar candidatos si se llega al informe sin entrar en read_cfi.
 * El borrado completo de anchors sigue al informe en receive. */
static void focal_clear(void)
{
    if (buoy_active) discard(&anchors, BUOY_BYTES);
    buoy_active = false;
    discard(&focal_attempt, sizeof focal_attempt);
    focal_fault = false;
}

/* Abrir una vista limpia solo despues del ultimo uso de los candidatos.
 * Una reapertura sin cierre borra el registro y mantiene el veto. */
static void buoy_begin(void)
{
    const bool fresh = !buoy_active && !focal_fault && !focal_attempt.state;
    buoy_active = false;
    discard(&anchors, BUOY_BYTES);
    discard(&focal_attempt, sizeof focal_attempt);
    focal_fault = !fresh || (uintptr_t)&anchors % _Alignof(uint32_t) != 0;
    buoy_active = !focal_fault;
}

/* Derivar los octetos del objeto completo. La resta evita desbordar
 * al validar incluso longitudes que no cabrian sumadas al inicio. */
static unsigned char *buoy_slice(size_t offset, size_t length)
{
    if (!buoy_active || !length || offset >= BUOY_BYTES || length > BUOY_BYTES - offset)
        return NULL;
    return (unsigned char *)&anchors + offset;
}

/* Validar ambas coordenadas antes de calcular el desplazamiento lineal. */
static unsigned char *buoy_slot(int t, int side)
{
    if ((unsigned)t >= TWIN_SLOTS || (unsigned)side >= 2) return NULL;
    return buoy_slice(t * BUOY_ROW + side * FOCAL_BYTES, FOCAL_BYTES);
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
    unsigned char *slot = i >= ANCHOR_CAL && i < PHASE_CAPACITY ?
                          buoy_slot(i - ANCHOR_CAL, shadow) : NULL;
    const bool ready = slot && phase_count == i + 1 && anchor_run && twin_active &&
                       !focal_attempt.state && !memcmp(slot, empty, sizeof empty);
    focal_attempt.state = ready ? FOCAL_ARMED : FOCAL_BAD;
    const int len = esp_sdr_si_from_capture(words, burst_n, start, 5, payload, capacity);
    if (!ready || !buoy_active || focal_attempt.state != FOCAL_DONE || len < 0 ||
        (size_t)len > capacity || !focal_valid(focal_attempt.value, si_used_cfi)) {
        focal_fault = true;
    } else {
        memcpy(slot, focal_attempt.value, FOCAL_BYTES);
    }
    discard(&focal_attempt, sizeof focal_attempt);
    return len;
}
