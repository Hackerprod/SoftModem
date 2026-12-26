/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* JOIN entrega su reserva al segundo circular justo al acabar PH7.
 * Las lecturas de calibracion no tienen fila LATE ni ocupan un hueco en ella. */
enum {
    TWIN_SLOTS = PHASE_CAPACITY - ANCHOR_CAL,
    LATE_OFFSET = TWIN_NCB * sizeof(int16_t),
    LATE_BYTES = TWIN_SLOTS * sizeof(struct late_row)
};
struct twin_storage {
    int16_t circular[TWIN_NCB];
    struct late_row late[TWIN_SLOTS];
    uint8_t state[TWIN_SLOTS], calibration[ANCHOR_CAL], equal[TWIN_SLOTS / 8];
    uint8_t reserved[12];
};
static struct late_row *late_rows;
_Static_assert(ANCHOR_CAL == 8 && TWIN_SLOTS == 96 && sizeof(struct late_row) == 18 &&
               (int)TWIN_MAX_K == (int)JOIN_BITS && (int)TWIN_NCB >= (int)JOIN_VALUES &&
               sizeof(struct epoch_counts) == 3 && ESP_SDR_RAR_CRC_BYTES == 3,
               "TWIN capacidades");
_Static_assert(offsetof(struct twin_storage, late) == LATE_OFFSET && LATE_OFFSET == 6336 &&
               offsetof(struct twin_storage, state) == LATE_OFFSET + LATE_BYTES &&
               offsetof(struct twin_storage, calibration) == 8160 &&
               offsetof(struct twin_storage, equal) == 8168 &&
               offsetof(struct twin_storage, reserved) == 8180 &&
               sizeof(struct twin_storage) == 2048 * sizeof *g_x0, "TWIN espacio en g_x0");
_Static_assert(_Alignof(float) % _Alignof(struct twin_storage) == 0 &&
               _Alignof(float) % _Alignof(struct anchor_sweep) == 0 &&
               LATE_OFFSET % _Alignof(struct late_row) == 0, "TWIN alineacion");

/* La reserva existe durante la inspeccion y las dos rondas del informe. */
static struct twin_storage *twin_data(void)
{
    return (struct twin_storage *)(void *)g_x0;
}

/* No formar nunca un puntero ocho filas antes del comienzo de LATE. */
static struct late_row *twin_late(int i)
{
    if (!late_rows || i < ANCHOR_CAL || i >= PHASE_CAPACITY) return NULL;
    return &late_rows[i - ANCHOR_CAL];
}

/* En calibracion Y1 solo ve el descriptor constante y vacio. */
static const struct late_row *twin_read_late(int i)
{
    static const struct late_row empty = {0};
    return i >= 0 && i < ANCHOR_CAL ? &empty : twin_late(i);
}

/* Dos controles de identidad por cada doce posiciones medidas. */
static bool twin_control(int i)
{
    return i >= ANCHOR_CAL && i < PHASE_CAPACITY && ((i - ANCHOR_CAL) / 2) % 6 == 0;
}

/* La primera medicion se ancla en PH0 sin arrastrar atrasos entre filas. */
static uint64_t twin_grid(int i)
{
    const int calibration = i < ANCHOR_CAL ? i : ANCHOR_CAL - 1;
    return 2ULL * calibration + 6ULL * (i - calibration);
}
