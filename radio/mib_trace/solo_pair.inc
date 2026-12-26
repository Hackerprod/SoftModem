/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Solo se conservan el veredicto y los ciclos de cada pareja posterior a CAL. */
enum {
    SOLO_PAIRS = (PHASE_CAPACITY - ANCHOR_CAL) / 2,
    SOLO_TICKS = 3,
    SOLO_TIMES = LATE_OFFSET + LATE_BYTES,
    SOLO_FLAGS = QUALITY_BYTES,
    SOLO_EXHAUSTED = 9,
    SOLO_ERROR = 10,
    SOLO_UPER = 16,
    SOLO_PREFIX = 32,
    SOLO_SAME = 64,
    SOLO_BAD = 128
};
_Static_assert(SOLO_PAIRS == 48 && ANCHOR_CAL + 2 * SOLO_PAIRS == PHASE_CAPACITY,
               "SOLO requiere 48 parejas completas");
_Static_assert(SOLO_TIMES + SOLO_TICKS * SOLO_PAIRS <= 2048 * sizeof *g_x0 &&
               SOLO_FLAGS + SOLO_PAIRS <= 2048 * sizeof *g_x1, "SOLO sin espacio");
_Static_assert(ESP_SDR_RAR_CRC_BYTES == 3, "SOLO requiere CRC de 24 bits");

/* Los dos punteros apuntan a octetos fuera de las regiones activas de SI. */
static uint8_t *solo_times(void)
{
    return (uint8_t *)(void *)g_x0 + SOLO_TIMES;
}

static uint8_t *solo_flags(void)
{
    return (uint8_t *)(void *)g_x1 + SOLO_FLAGS;
}

static void solo_clear(void)
{
    discard(solo_times(), SOLO_PAIRS * SOLO_TICKS);
    discard(solo_flags(), SOLO_PAIRS);
}

/* El propietario es la iteracion de read_cfi. Solo SI recibe este prestamo. */
struct solo_primary {
    uint8_t payload[JOIN_BYTES];
    int k, rv, len;
    unsigned iteration;
    bool prefix;
};
static struct solo_primary *solo_active;

/* Elegir antes del CRC las dos plazas de control de cada grupo de ocho. */
static bool solo_control(int i)
{
    unsigned residue = ((i - ANCHOR_CAL) / 2) % 8;
    return residue == 0 || residue == 2;
}

/* Guardar la segunda antes de saturar. Nunca reconstruirla por diferencia.
 * El primer bloque ya liberado deja current nulo incluso en un control valido. */
unsigned *sib_pair_llr(int16_t *demi, int k, int rv);
unsigned *sib_pair_llr(int16_t *demi, int k, int rv)
{
    struct join_result *j = join_state.current;
    if (!demi || !join_soft || !phase_rows || phase_count <= 0 ||
        phase_count > PHASE_CAPACITY || k <= 24 || k > JOIN_BITS || k % 8 ||
        rv != join_rv(phase_rows[phase_count - 1].phase)) return NULL;
    int n = 3 * (k + 4);
    if (j && j->mix && !join_state.second) {
        memcpy(join_soft, demi, n * sizeof *demi);
        join_state.k = k;
        return NULL;
    }
    if (!join_state.second) return NULL;
    if (j && j->mix && join_state.k == k) {
        for (int p = 0; p < n; p++) {
            int16_t second = demi[p];
            int32_t sum = (int32_t)second + join_soft[p];
            demi[p] = sum > INT16_MAX ? INT16_MAX : sum < INT16_MIN ? INT16_MIN : (int16_t)sum;
            if (solo_active) join_soft[p] = second;
        }
        j->used = 1;
    } else if (solo_active && solo_control(phase_count - 1)) {
        memcpy(join_soft, demi, n * sizeof *demi);
    } else {
        return NULL;
    }
    if (!solo_active) return NULL;
    solo_active->k = k;
    solo_active->rv = rv;
    return &solo_active->iteration;
}

int solo_decode(int16_t *llr, int k, uint8_t *out, size_t capacity);
static int probe_parse(const uint8_t *data, int len);

/* Revisar las dos asignaciones antes de entregar un bloque al observador. */
static bool solo_source(int i)
{
    const struct phase_row *p = &phase_rows[i];
    const struct quality_row *q = &quality_rows[i];
    const int phase = 2 * (phase_mode - 2) + 4 * (i & 1);
    return p->ok && p->work && p->grant && !p->veto && join_rows[i].trust &&
           p->phase == phase && p->rv == join_rv(phase) && p->arm == phase_mode - 2 &&
           q->cfi >= 1 && q->cfi <= 3 && q->nr >= 1 && q->nr <= 50 &&
           q->rb >= 0 && q->rb <= 50 - q->nr && !q->invalid &&
           q->k > 24 && q->k <= JOIN_BITS && !(q->k % 8);
}

/* Ejecutar solo tras congelar los contadores y el resultado de las dos mascaras.
 * Un error del observador no equivale a ocho llamadas sin CRC valido. */
static uint8_t solo_compare(int i, bool valid, const struct solo_primary *primary)
{
    const struct phase_row *p = &phase_rows[i];
    const struct join_result *j = &join_rows[i];
    const int k = primary->k;
    if (!valid || !solo_source(i) || !join_soft || k != quality_rows[i].k ||
        si_used_cfi != quality_rows[i].cfi || primary->rv != p->rv ||
        primary->iteration > 8 || p->crc != (primary->iteration != 0) ||
        primary->len != (p->crc ? k / 8 - (int)ESP_SDR_RAR_CRC_BYTES : 0) ||
        j->accepted != (p->crc && p->uper)) return SOLO_BAD | SOLO_ERROR;
    if (j->used && (!solo_source(i - 1) || phase_rows[i - 1].crc ||
                    quality_rows[i - 1].k != k || join_state.k != k ||
                    p->step != 2 || p->dt <= 0)) return SOLO_BAD | SOLO_ERROR;

    uint8_t out[JOIN_BYTES] = {0};
    int call = solo_decode(join_soft, k, out, sizeof out);
    uint8_t flags = SOLO_BAD | SOLO_ERROR;
    if (call >= 0 && call <= 8) {
        bool prefix = false, uper = false;
        if (call) {
            const int len = k / 8 - (int)ESP_SDR_RAR_CRC_BYTES;
            struct sib1_info info = {0};
            prefix = sib1_cell(out, len, &info) == 0;
            uper = probe_parse(out, len) == 0;
            discard(&info, sizeof info);
        }
        flags = (call ? call : SOLO_EXHAUSTED) |
                (uper ? SOLO_UPER : 0) | (prefix ? SOLO_PREFIX : 0);
        bool primary_ok = p->crc && primary->prefix && p->uper && j->accepted;
        bool shadow_ok = call && prefix && uper;
        if (p->crc != primary_ok || (call != 0) != shadow_ok) flags |= SOLO_BAD;
        if (!j->used || (primary_ok && shadow_ok)) {
            bool same = !memcmp(primary->payload, out, k / 8);
            if (!j->used)
                same = same && primary->iteration == (unsigned)call &&
                       p->crc == (call != 0) && primary->prefix == prefix && p->uper == uper;
            flags |= same ? SOLO_SAME : SOLO_BAD;
        }
    }
    discard(out, sizeof out);
    return flags;
}

/* Borrar la copia aun si fallo la mascara, sin depender de la longitud de JOIN. */
static void solo_finish(int i, bool valid, struct solo_primary *primary)
{
    const int pair = (i - ANCHOR_CAL) / 2;
    const struct join_result *j = &join_rows[i];
    bool wanted = j->used || (j->trust && solo_control(i));
    uint64_t start = wanted ? sdr_cycles64() : 0;
    uint8_t flags = wanted ? solo_compare(i, valid, primary) : 0;
    if (primary->k)
        discard(join_soft, 3 * (primary->k + 4) * sizeof *join_soft);
    if (!wanted) return;

    uint64_t ticks = sdr_cycles64() - start;
    if (!ticks || ticks >= (1ULL << (8 * SOLO_TICKS))) flags = SOLO_BAD | SOLO_ERROR;
    if ((flags & 15) != SOLO_ERROR) {
        for (int b = 0; b < SOLO_TICKS; b++)
            solo_times()[pair * SOLO_TICKS + b] = (uint8_t)(ticks >> (8 * b));
    }
    solo_flags()[pair] = flags;
}
