/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Solo para el banco de PC. Ninguna marca ni respuesta proviene de la placa. */
static void guards(void);
static void prepare(int mode);
static void read_cfi(struct stats *s, uint64_t frame, int sfn, int pci, double period);

enum { midpoint_limit = 2850, timing_cases = midpoint_limit + 3,
       timing_rounds = (timing_cases + PHASE_CAPACITY - 1) / PHASE_CAPACITY };
static struct midpoint_trial {
    uint64_t projected, stamp;
    int offset, correction;
    bool refined, lock;
} schedule[PHASE_CAPACITY];
static unsigned requests, refinements;
static int next_request, timing_index;

/* Verificar el instante absoluto de cada llamada antes de simular el retardo.
 * El limite superior mas uno es una marca imposible que se inyecta a proposito. */
static uint64_t midpoint_stamp(uint64_t at)
{
    assert(position == next_request && position >= 0 && position < PHASE_CAPACITY);
    ++next_request;
    ++requests;
    struct midpoint_trial *trial = &schedule[position];
    assert(at < trial->projected && trial->projected - at == midpoint_limit);
    assert(2 * (trial->projected - at) + ms == (uint64_t)burst_n * 15);
    return trial->stamp;
}

/* Separar la comprobacion del redondeo de la respuesta sintetica del prefijo.
 * Sin deteccion se conserva el nominal, incluida su correccion nula. */
static int midpoint_refine(int nominal, bool *locked)
{
    struct midpoint_trial *trial = &schedule[position];
    assert(!trial->refined && trial->offset >= 0);
    assert(nominal == (8 * trial->offset + 62) / 125);
    trial->refined = true;
    ++refinements;
    if (timing_index >= 0) {
        static const int starts[] = {-80, -1, 0, 182, 361, 364, 365, 366};
        const int kind = (timing_index + position) % 10;
        if (kind < 8) trial->correction = starts[kind] - nominal;
        trial->lock = kind != 9;
        assert(abs(trial->correction) <= cp_span);
    }
    *locked = trial->lock;
    return nominal + trial->correction;
}

/* Usar el calendario por tramas de los estimulos del banco y redondeo racional.
 * No consultar projected_at, twin_grid, phase_rows ni el primer plazo observado.
 * En el ensayo de retraso solo PH14 avanza ocho tramas respecto a su objetivo. */
static void midpoint_read(struct stats *s, int mode, int inv, int index, int ppb)
{
    const uint64_t epoch = now;
    const int sfn = inv ? 955 : 0;
    const int target = mode == 2 ? 0 : 2;
    int first = inv ? 1024 - 50 : sfn;
    while (first % 8 != target) ++first;
    const uint64_t scale = UINT64_C(1000000000);
    const uint64_t frame = (uint64_t)frame_cycles * (1000000000 + ppb);
    const uint64_t origin = epoch + ((1 + 2 * (sfn % 2)) * frame + scale) / (2 * scale);
    const int base = first - sfn - (sfn % 2);
    next_request = 0;
    timing_index = index;
    for (int i = 0; i < PHASE_CAPACITY; ++i) {
        int frames = base + (i < 8 ? 4 * i : 28 + 12 * (i - 7));
        if (fault == LATE_SLOT && i == 14) frames += 8;
        const uint64_t projected = origin + (frames * frame + scale / 2) / scale;
        /* El retardo de cada barrido TWIN es constante para mantener sus dt.
         * Los ensayos de reloj cambian el retardo dentro de cada barrido. */
        int offset = midpoint_limit - (fault == NORMAL ? 0 : 88 + 4 * (fault - 1));
        if (index >= 0) {
            const int test = index + i;
            offset = test < timing_cases ? test - 1 : midpoint_limit;
        }
        schedule[i] = (struct midpoint_trial){
            .projected=projected, .stamp=(uint64_t)((int64_t)projected - offset),
            .offset=offset, .lock=offset >= 0
        };
    }
    read_cfi(s, epoch, sfn, 0, (double)frame / (double)scale);
    assert(next_request == PHASE_CAPACITY && phase_count == PHASE_CAPACITY);
    for (int i = 0; i < PHASE_CAPACITY; ++i) {
        const struct midpoint_trial *trial = &schedule[i];
        assert(rows[i].ok && rows[i].offset == trial->offset);
        assert(rows[i].dt == (i ? (int64_t)(trial->stamp - schedule[i-1].stamp) : 0));
        assert(trial->refined == (trial->offset >= 0));
        assert(rows[i].lock == trial->lock && rows[i].cp == trial->correction);
        if (index < 0) continue;
        /* Registrar ambos ejemplares Y1 aun para marcadores fuera de limites.
         * La admision es tarea del lector, no de estos dobles del receptor. */
        for (unsigned round = 0; round < 2; ++round) {
            uint8_t packet[Y1_BYTES];
            int64_t offset, dt;
            int16_t cp;
            assert(y1_pack(packet, i, round));
            memcpy(&offset, packet + 10, sizeof offset);
            memcpy(&cp, packet + 18, sizeof cp);
            memcpy(&dt, packet + 20, sizeof dt);
            assert(offset == trial->offset && cp == trial->correction && dt == rows[i].dt);
            assert(!!(packet[3] & 8) == trial->lock);
        }
    }
}

/* Sin registros de decodificacion se prueba el reloj incluso con prefijos
 * fuera del banco. Estos intentos no se presentan como lecturas de SI. */
static void midpoint_clocks(void)
{
    const uint32_t hz = esp_sdr_rx_rate_hz(ESP_SDR_RATE_16MSPS);
    assert(hz == 16000000U && burst_n == 16380 && cp_span == 400);
    assert(us * 1000000U == 15U * hz && ms == 240000 && frame_cycles == 2400000);
    const unsigned transfer = requests;
    assert(transfer == 4 * RUNS * PHASE_CAPACITY && refinements == transfer);
    fault = NORMAL;
    for (int trial = 0; trial < timing_rounds; ++trial) {
        int mode = 2 + trial % 2;
        prepare(mode);
        join_inverse = (trial / 2) % 2;
        directed = join_inverse != 0;
        struct stats s = {0};
        midpoint_read(&s, mode, join_inverse, trial * PHASE_CAPACITY,
                      trial % 2 ? -3971 : 6481);
        assert(!s.si_attempts && s.si_cap == PHASE_CAPACITY);
        assert(s.timing_ok == PHASE_CAPACITY - (trial == 0));
        assert(!join_soft && !twin_active && !quality_current && !smooth_current);
        guards();
        late_rows = NULL;
        anchor_run = NULL;
        quality_rows = NULL;
    }
    assert(requests - transfer == timing_rounds * PHASE_CAPACITY);
    assert(refinements + 1 == requests);
    printf("PASS MIDPOINT adelanto=%d transferencia=%u reloj=%u nominales=%u offsets=%d\n",
           midpoint_limit, transfer, requests - transfer, refinements, timing_cases);
}
