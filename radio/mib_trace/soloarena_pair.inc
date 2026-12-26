/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Cada grupo de seis parejas requiere una mascara de origen adicional. */
enum {
    SOLO_PAIRS = (PHASE_CAPACITY - ANCHOR_CAL) / 2,
    SOLO_TICKS = 3,
    SOLO_TIMES = LATE_OFFSET + LATE_BYTES,
    SOLO_FLAGS = QUALITY_BYTES,
    SOLO_MASKS = SOLO_FLAGS + SOLO_PAIRS,
    SO1_ROWS = 6,
    SO1_GROUPS = SOLO_PAIRS / SO1_ROWS,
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
               SOLO_MASKS + SO1_GROUPS <= 2048 * sizeof *g_x1, "SOLOARENA sin espacio");
_Static_assert((int)JOIN_BYTES == (int)SOLO_MAX_BYTES && SO1_GROUPS == 8 &&
               SO1_GROUPS * SO1_ROWS == SOLO_PAIRS, "SOLOARENA requiere ocho mascaras");
_Static_assert(ESP_SDR_RAR_CRC_BYTES == 3, "SOLO requiere CRC de 24 bits");

/* Los tres punteros apuntan a octetos fuera de las regiones activas de SI. */
static uint8_t *solo_times(void)
{
    return (uint8_t *)(void *)g_x0 + SOLO_TIMES;
}

static uint8_t *solo_flags(void)
{
    return (uint8_t *)(void *)g_x1 + SOLO_FLAGS;
}

static uint8_t *solo_masks(void)
{
    return (uint8_t *)(void *)g_x1 + SOLO_MASKS;
}

static void solo_clear(void)
{
    discard(solo_times(), SOLO_PAIRS * SOLO_TICKS);
    discard(solo_flags(), SOLO_PAIRS);
    discard(solo_masks(), SO1_GROUPS);
}

/* El propietario es la iteracion de read_cfi. Solo SI recibe este prestamo. */
struct solo_primary {
    uint8_t payload[JOIN_BYTES];
    int k, rv, len;
    unsigned iteration;
    enum solo_origin origin;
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
unsigned *sib_pair_llr(int16_t *demi, int k, int rv, enum solo_origin origin)
{
    if (solo_active) solo_active->origin = origin;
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

/* Se conserva el primer fallo. La comprobacion de identidad tambien
 * cubre los octetos del CRC y el agotamiento de las ocho iteraciones. */
static int solo_compare(int i, bool valid, const struct solo_primary *primary,
                        enum solo_origin *shadow)
{
    if (!primary || !phase_rows || !quality_rows || !join_soft || !valid ||
        primary->k <= 24 || primary->k > JOIN_BITS || primary->k % 8 ||
        primary->iteration > 8) return -SOLO_PRIMARY;
    const struct phase_row *p = &phase_rows[i];
    const struct join_result *j = &join_rows[i];
    const int k = primary->k;
    if (p->crc != (primary->iteration != 0) ||
        primary->len != (p->crc ? k / 8 - (int)ESP_SDR_RAR_CRC_BYTES : 0))
        return -SOLO_PRIMARY;
    if (!solo_source(i) || k != quality_rows[i].k || primary->rv != p->rv ||
        si_used_cfi != quality_rows[i].cfi) return -SOLO_PAIR;
    if (j->used && (!solo_source(i - 1) || phase_rows[i - 1].crc ||
                    quality_rows[i - 1].k != k || join_state.k != k ||
                    p->step != 2 || p->dt <= 0)) return -SOLO_PAIR;
    if (primary->prefix != p->crc || p->uper != p->crc || j->accepted != p->crc)
        return -SOLO_VALIDATION;

    uint8_t out[JOIN_BYTES] = {0};
    int call = solo_decode(join_soft, k, out, sizeof out, primary->origin, shadow);
    int result = call;
    if (call > 8 || call < -SOLO_RESTORE) result = -SOLO_TURBO;
    else if (call >= 0) {
        bool prefix = false, uper = false;
        if (call) {
            const int len = k / 8 - (int)ESP_SDR_RAR_CRC_BYTES;
            struct sib1_info info = {0};
            prefix = sib1_cell(out, len, &info) == 0;
            uper = probe_parse(out, len) == 0;
            discard(&info, sizeof info);
        }
        const bool compare = !j->used || (p->crc && call);
        if ((*shadow != SOLO_OWN && *shadow != SOLO_ARENA) || *shadow != primary->origin)
            result = -SOLO_ORIGIN;
        else if (prefix != (call != 0) || uper != (call != 0))
            result = -SOLO_VALIDATION;
        else if ((compare && memcmp(primary->payload, out, k / 8)) ||
                 (!j->used && (primary->iteration != (unsigned)call ||
                               p->crc != (call != 0) || primary->prefix != prefix ||
                               p->uper != uper)))
            result = -SOLO_IDENTITY;
        else
            result = (call ? call : SOLO_EXHAUSTED) | (uper ? SOLO_UPER : 0) |
                     (prefix ? SOLO_PREFIX : 0) | (compare ? SOLO_SAME : 0);
    }
    discard(out, sizeof out);
    return result;
}

/* Los errores no llevan ciclos ni activan la mascara de reserva temporal.
 * Si se rechazo la estructura tampoco se puede confiar en su longitud. */
static void solo_finish(int i, bool valid, struct solo_primary *primary)
{
    if (i < ANCHOR_CAL || i >= PHASE_CAPACITY || !(i & 1)) return;
    const int pair = (i - ANCHOR_CAL) / 2;
    const struct join_result *j = &join_rows[i];
    const bool wanted = j->used || (j->trust && solo_control(i));
    enum solo_origin shadow = SOLO_UNKNOWN;
    const uint64_t start = wanted ? sdr_cycles64() : 0;
    int result = wanted ? solo_compare(i, valid, primary, &shadow) : 0;
    if (join_soft && primary && primary->k) {
        const int n = primary->k > 24 && primary->k <= JOIN_BITS && !(primary->k % 8) ?
                      3 * (primary->k + 4) : JOIN_VALUES;
        discard(join_soft, n * sizeof *join_soft);
    }
    const uint64_t ticks = wanted ? sdr_cycles64() - start : 0;
    uint8_t *detail = solo_times() + pair * SOLO_TICKS;
    uint8_t *mask = solo_masks() + pair / SO1_ROWS;
    const uint8_t bit = 1U << (pair % SO1_ROWS);
    *mask &= (uint8_t)~bit;
    solo_flags()[pair] = 0;
    discard(detail, SOLO_TICKS);
    if (!wanted) return;

    if (result >= 0 && (!ticks || ticks >= (1ULL << (8 * SOLO_TICKS))))
        result = -SOLO_DURATION;
    if (result < 0) {
        solo_flags()[pair] = SOLO_BAD | SOLO_ERROR;
        detail[0] = (uint8_t)-result;
        detail[1] = primary && (primary->origin == SOLO_OWN || primary->origin == SOLO_ARENA)
                    ? primary->origin : SOLO_UNKNOWN;
        detail[2] = shadow == SOLO_OWN || shadow == SOLO_ARENA ? shadow : SOLO_UNKNOWN;
        return;
    }
    if (shadow == SOLO_ARENA) *mask |= bit;
    for (int b = 0; b < SOLO_TICKS; b++) detail[b] = (uint8_t)(ticks >> (8 * b));
    solo_flags()[pair] = (uint8_t)result;
}
