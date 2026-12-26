/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Banco PC. Ninguna de estas funciones se incorpora en el receptor. */
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int test_k, vector_id, test_route;
static unsigned case_id;
#define CHECK(cond) do { if (!(cond)) { \
    fprintf(stderr, "FAIL linea %u K %d vector %d origen %d caso %u  %s\n", \
            (unsigned)__LINE__, test_k, vector_id, test_route, case_id, #cond); \
    exit(1); \
} } while (0)

/* Registrar todas las reservas, incluso las que el intercalador rebobina. */
static unsigned allocations, failed, system_attempts;
static size_t ends[64];
static void note_allocation(void *data, size_t end)
{
    CHECK(allocations < sizeof ends / sizeof *ends);
    if (!data) failed++;
    ends[allocations++] = end;
}

/* Solo se reemplazan servicios de sistema y extensiones del compilador. */
static void *sdr_malloc(size_t n) { (void)n; system_attempts++; return NULL; }
static uint32_t sdr_cycles32(void) { static uint32_t tick; return ++tick; }
static unsigned popcount_local(unsigned x)
{
    unsigned count = 0;
    for (; x; x &= x - 1) count++;
    return count;
}
#define __builtin_popcount popcount_local
#define __attribute__(x)
#define bzero(p, n) memset(p, 0, n)
#define ERROR(...) ((void)0)
#define perror(...) ((void)0)
#define srsran_vec_fprint_bs(...) ((void)0)
#define srsran_vec_fprint_s(...) ((void)0)
#define free(p) ((void)(p))
#define CONFIG_LTE_PHY_ANY_CELL 1
#include "actual.inc"
#include "soloarena_types.inc"
_Static_assert((int)JOIN_BYTES - (int)SOLO_MAX_BYTES == 0, "Capacidad distinta de JOIN");
_Static_assert(sizeof(void *) * 8 == HOST_BITS, "ABI incorrecta");
_Static_assert(SOLO_UNKNOWN == 0 && SOLO_OWN == 1 && SOLO_ARENA == 2, "Origen incompatible");

/* Las dos versiones se ejecutan dentro del mismo proceso y con el mismo turbo. */
static void *quality_current, *smooth_current, *late_current, *epoch_current;
static unsigned dual_submit, dual_join;
#define solo_decode old_decode
#define si_decoder old_decoder
#include "solo_phy.inc"
#undef solo_decode
#undef si_decoder

/* El espacio ampliado permite probar todas las longitudes legales en ambas ABI.
 * Los limites de cada reserva se vuelven a probar con su capacidad exacta. */
enum { GUARD = 32, POISON = 0xA5, ROOM = 3 * PUSCH_ARENA_BYTES + sizeof(srsran_tdec_t) };
__declspec(align(16)) static uint8_t bank[ROOM + 2 * GUARD];
__declspec(align(16)) static uint8_t own[sizeof(srsran_tdec_t) + 2 * GUARD];
__declspec(align(16)) static int16_t llr[JOIN_VALUES + 16], snapshot[JOIN_VALUES + 16];
static uint8_t reference[JOIN_BYTES], expected[JOIN_BYTES], output[JOIN_BYTES + 2 * GUARD];
static enum solo_origin recorded;
static unsigned iteration, calls, exchanges;
static size_t released;
static struct gap_counters before_gap;
static struct cost_counters before_cost;
static unsigned before_grants;

static bool filled(const void *data, size_t n, uint8_t byte)
{
    const uint8_t *p = data;
    while (n--) if (*p++ != byte) return false;
    return true;
}

/* Sustituir solo la entrega a JOIN. El banco parte de la segunda lectura sola. */
unsigned *sib_pair_llr(int16_t *demi, int k, int rv, enum solo_origin origin)
{
    CHECK(recorded == SOLO_UNKNOWN && k == test_k && rv == 0);
    CHECK(!memcmp(demi, snapshot, 3U * (k + 4) * sizeof *demi));
    recorded = origin;
    return &iteration;
}

/* Reproducir la seleccion primaria y su entrega de resultado en SF5. */
static int primary_decode(int K, int16_t *demi, uint8_t *out, int *crc_ok, srsran_tdec_t *decoder)
{
    struct { srsran_tdec_t *decoder; struct pusch_workspace turbo_workspace; } cfg = {decoder};
    struct gap_block block = {0}, *gap = &block;
    const int subframe = 5, rv = 0, outlen = 3 * (K + 4);
#define control (&cfg)
#include "primary.inc"
#undef control
    return result;
}

enum injection {
    NORMAL, STOPPED, BAD_ITER, BAD_CRC, BAD_CALLS, UNSUPPORTED, UNIFORM, GRANTS, RESTORE,
    OFFSET_DECODER, OVERLAP_DECODER
};
static enum injection inject;

/* Verificar los argumentos en la frontera del turbo y alterar solo los casos
 * negativos de contadores, siempre despues de ejecutar el decodificador real. */
static int observe_turbo(struct gap_block *gap, srsran_tdec_t *dec,
                         int16_t *input, int k, uint8_t *out, int *crc)
{
    const size_t size = 3U * (k + 4) * sizeof *input;
    CHECK(++calls == 1 && k == test_k && gap->turbo && !gap->stopped);
    CHECK(filled(&gap_session, sizeof gap_session, 0));
    CHECK(filled(&cost_session, sizeof cost_session, 0) && public_grants == 0);
    CHECK((void *)input == arena.data && !((uintptr_t)input % 16) && !((uintptr_t)dec % 16));
    CHECK(!memcmp(input, snapshot, size));
    CHECK(filled((uint8_t *)input + size, 16 * sizeof *input, 0));
    if (test_route == SOLO_OWN) {
        CHECK((void *)dec == own + GUARD && allocations == 1);
    } else {
        size_t start = (size + 16 * sizeof *input + 15U) & ~(size_t)15U;
        CHECK((void *)dec == arena.data + start && allocations == 2);
        CHECK(arena.used == start + sizeof *dec);
    }
    int result = pdsch_turbo(gap, dec, input, k, out, crc);
    CHECK(!memcmp(input, snapshot, size));
    CHECK(filled((uint8_t *)input + size, 16 * sizeof *input, 0));
    switch (inject) {
        case STOPPED: gap->stopped = true; break;
        case BAD_ITER: gap->accepted = 9; break;
        case BAD_CRC: *crc ^= 1; break;
        case BAD_CALLS: cost_session.calls++; break;
        case UNSUPPORTED: cost_session.unsupported++; break;
        case UNIFORM: gap_session.uniform = cost_session.calls + 1; break;
        case GRANTS: public_grants++; break;
        default: break;
    }
    return result;
}

/* Registrar la extension real devuelta y simular un cierre inconsistente. */
static struct pusch_workspace observe_exchange(struct pusch_workspace work)
{
    struct pusch_workspace prior = pusch_arena_exchange(work);
    if (++exchanges == 3) {
        released = prior.used;
        if (inject == RESTORE) prior.capacity++;
    }
    return prior;
}

/* Dos respuestas anormales del asignador para probar el rechazo antes del
 * primer acceso al decodificador temporal. El resto usa vecstub sin cambios. */
static void *observe_alloc(uint32_t bytes)
{
    void *p = pusch_arena_alloc(bytes);
    if (p && allocations == 2) {
        if (inject == OFFSET_DECODER) {
            CHECK(arena.used < arena.capacity);
            arena.used++;
            return (uint8_t *)p + 1;
        }
        if (inject == OVERLAP_DECODER) return arena.data;
    }
    return p;
}
#define pdsch_turbo observe_turbo
#define pusch_arena_exchange observe_exchange
#define pusch_arena_alloc observe_alloc
#include "soloarena_phy.inc"
#undef pusch_arena_alloc
#undef pdsch_turbo
#undef pusch_arena_exchange

/* Relleno no nulo para detectar omisiones de limpieza y sobreescrituras. */
static void prepare(enum solo_origin route, size_t capacity)
{
    CHECK(capacity <= ROOM);
    case_id++;
    test_route = route;
    memset(bank, POISON, sizeof bank);
    memset(own, POISON, sizeof own);
    memset(output, POISON, sizeof output);
    arena = (struct pusch_workspace){bank + GUARD, capacity, 0};
    si_decoder = route == SOLO_OWN ? (void *)(own + GUARD) : NULL;
    dual_submit = dual_join = 17;
    quality_current = smooth_current = late_current = epoch_current = NULL;
    memset(&gap_session, 0x33, sizeof gap_session);
    memset(&cost_session, 0x44, sizeof cost_session);
    cost_session.pending_loss = true;
    public_grants = 43;
    before_gap = gap_session;
    before_cost = cost_session;
    before_grants = public_grants;
    recorded = SOLO_UNKNOWN;
    iteration = UINT32_MAX;
    allocations = failed = calls = exchanges = 0;
    released = 0;
    inject = NORMAL;
}

/* El banco exige que la sombra nunca cambie las decisiones de la primaria. */
static void counters(void)
{
    CHECK(!memcmp(&gap_session, &before_gap, sizeof gap_session));
    CHECK(!memcmp(&cost_session, &before_cost, sizeof cost_session));
    CHECK(public_grants == before_grants);
    CHECK(filled(&saved_gap, sizeof saved_gap, 0));
    CHECK(filled(&saved_cost, sizeof saved_cost, 0) && !saved_grants);
    CHECK(!system_attempts && !memcmp(llr, snapshot, sizeof llr));
}

/* Verificar que la arena vuelve a su propietario incluso al rechazar un caso.
 * El prefijo usado se borra y las regiones ajenas mantienen todos sus bytes. */
static void probe(int16_t *src, int k, uint8_t *out, size_t capacity, enum solo_origin primary,
                  enum solo_origin wanted, int expected_result, unsigned wanted_calls)
{
    struct pusch_workspace initial = arena;
    srsran_tdec_t *decoder = si_decoder;
    unsigned sent = dual_submit, joined = dual_join;
    void *q = quality_current, *s = smooth_current, *l = late_current, *e = epoch_current;
    enum solo_origin shadow = (enum solo_origin)99;
    int result = solo_decode(src, k, out, capacity, primary, &shadow);
    if (result != expected_result || shadow != wanted)
        fprintf(stderr, "Resultado %d esperado %d origen %d esperado %d\n",
                result, expected_result, shadow, wanted);
    CHECK(result == expected_result && shadow == wanted && calls == wanted_calls);
    CHECK(arena.data == initial.data && arena.capacity == initial.capacity);
    CHECK(arena.used == initial.used && decoder == si_decoder);
    CHECK(dual_submit == sent && dual_join == joined && quality_current == q);
    CHECK(smooth_current == s && late_current == l && epoch_current == e);
    CHECK(released <= initial.capacity && (!allocations || exchanges == 3));
    if (calls) CHECK(released >= (3U * (k + 4) + 16U) * sizeof *src);
    size_t begin = arena.data ? (size_t)(arena.data - bank) : GUARD;
    CHECK(filled(bank, begin, POISON) && filled(bank + begin, released, 0));
    CHECK(filled(bank + begin + released, sizeof bank - begin - released, POISON));
    CHECK(filled(own, GUARD, POISON) && filled(own + sizeof own - GUARD, GUARD, POISON));
    CHECK(filled(own + GUARD, sizeof *decoder, calls && wanted == SOLO_OWN ? 0 : POISON));
    if (allocations) {
        size_t bytes = (size_t)k / 8;
        CHECK(out == output + GUARD && filled(output, GUARD, POISON));
        CHECK(filled(out + bytes, sizeof output - GUARD - bytes, POISON));
        CHECK(result < 0 ? filled(out, bytes, 0) : !memcmp(out, reference, bytes));
    } else {
        CHECK(result < 0 && filled(output, sizeof output, POISON));
    }
    counters();
}

static void shadow_run(enum solo_origin primary, enum solo_origin wanted,
                       int expected_result, unsigned wanted_calls)
{
    probe(llr, test_k, output + GUARD, test_k / 8, primary, wanted, expected_result, wanted_calls);
}

/* Generacion independiente del CRC24A bit a bit. Las paridades se dejan
 * neutras en los controles de salida conocida. El ruido cubre las tres ramas. */
enum vectors { GOOD, SECOND_CALL, WRONG_CRC, ALL_ZERO, ALL_ONE, NOISE, VECTOR_COUNT };
static void synth(int k, int v)
{
    test_k = k;
    vector_id = v;
    const int bytes = k / 8, payload = bytes - ESP_SDR_RAR_CRC_BYTES;
    uint32_t crc = 0;
    for (int i = 0; i < payload; i++) {
        expected[i] = (uint8_t)(k + 83 * i + 19);
        if (v == SECOND_CALL && !i) expected[i] |= 0x80;
        for (int b = 7; b >= 0; b--) {
            unsigned mix = ((crc >> 23) ^ (expected[i] >> b)) & 1U;
            crc = ((crc << 1) & 0xffffffU) ^ (mix ? 0x864cfbU : 0);
        }
    }
    for (int i = 0; i < 3; i++) expected[payload + i] = (uint8_t)(crc >> (16 - i * 8));
    if (v == WRONG_CRC) expected[bytes - 1] ^= 1;
    if (v == ALL_ZERO || v == ALL_ONE) memset(expected, v == ALL_ZERO ? 0 : 255, bytes);
    memset(llr, POISON, sizeof llr);
    memset(llr, 0, 3U * (k + 4) * sizeof *llr);
    for (int i = 0; i < k; i++) llr[i * 3] = (expected[i / 8] >> (7 - i % 8)) & 1 ? 71 : -71;
    /* El primer bit pasa por la posicion cero del intercalador. Solo el
     * segundo constituyente recibe evidencia de ese uno en su paridad. */
    if (v == SECOND_CALL) {
        llr[0] = 0;
        llr[2] = 71;
    }
    if (v == NOISE) {
        uint32_t seed = 0x5eab73U + k;
        for (int i = 0; i < 3 * (k + 4); i++) {
            seed = 1664525U * seed + 1013904223U;
            llr[i] = (int16_t)((int)(seed >> 25) - 64);
        }
    }
    memcpy(snapshot, llr, sizeof llr);
}

/* Medir el resultado de la primaria y su entrega del origen sin sustituir
 * el turbo. Las salidas conocidas se comprueban contra la entrada original. */
static int baseline(enum solo_origin origin)
{
    prepare(origin, ROOM);
    memset(&gap_session, 0, sizeof gap_session);
    memset(&cost_session, 0, sizeof cost_session);
    int crc = -1;
    CHECK(!primary_decode(test_k, llr, output + GUARD, &crc, si_decoder));
    CHECK(recorded == origin && !failed && iteration <= 8 && crc == (iteration > 0));
    CHECK(cost_session.calls == (iteration ? iteration : 8) && !cost_session.unsupported);
    CHECK(!memcmp(snapshot, llr, sizeof llr));
    CHECK(filled(output, GUARD, POISON) && filled(output + GUARD + test_k / 8,
          sizeof output - GUARD - test_k / 8, POISON));
    if (vector_id != NOISE) {
        CHECK(iteration == (vector_id == GOOD ? 1U : vector_id == SECOND_CALL ? 2U : 0U));
        CHECK(!memcmp(output + GUARD, expected, test_k / 8));
    }
    if (origin == SOLO_ARENA) memcpy(reference, output + GUARD, test_k / 8);
    else CHECK(!memcmp(output + GUARD, reference, test_k / 8));
    return (int)iteration;
}

/* SOLO rechazaba la misma entrada si no habia bloque propio. Acreditar el
 * rechazo anterior de forma directa, sin usar una lectura de campo. */
static void previous(enum solo_origin origin, int result)
{
    prepare(origin, ROOM);
    old_decoder = si_decoder;
    int prior = old_decode(llr, test_k, output + GUARD, test_k / 8);
    if (origin == SOLO_OWN) {
        CHECK(prior == result && !memcmp(output + GUARD, reference, test_k / 8));
    } else {
        CHECK(prior == -EINVAL && !allocations && filled(output, sizeof output, POISON));
    }
    CHECK(!arena.used && !failed);
    counters();
}

static unsigned short_input, short_decoder, short_internal, exact;

/* Retirar un byte a cada frontera observada. No se predice el tamano del
 * decodificador ni el numero o la longitud de sus reservas internas. */
static void capacities(enum solo_origin route, int decision)
{
    const unsigned count = allocations;
    size_t plan[sizeof ends / sizeof *ends];
    memcpy(plan, ends, sizeof ends);
    CHECK(count > 2 && plan[0] == (3U * (test_k + 4) + 16U) * sizeof *llr);
    for (unsigned i = 0; i < count; i++) {
        CHECK(plan[i] > (i ? plan[i - 1] : 0));
        prepare(route, plan[i] - 1);
        if (i == 0) {
            shadow_run(route, SOLO_UNKNOWN, -SOLO_INPUT, 0);
            short_input++;
        } else if (route == SOLO_ARENA && i == 1) {
            shadow_run(route, SOLO_UNKNOWN, -SOLO_DECODER, 0);
            short_decoder++;
        } else {
            shadow_run(route, route, -SOLO_TURBO, 1);
            short_internal++;
        }
        CHECK(failed && allocations > i && ends[i] == (i ? plan[i - 1] : 0));
    }
    prepare(route, plan[count - 1]);
    shadow_run(route, route, decision, 1);
    CHECK(!failed && released == arena.capacity && allocations == count);
    exact++;
}

static void equivalence(void)
{
    unsigned sizes = 0, vectors = 0, good = 0, rejected = 0;
    for (int idx = 0; idx < SRSRAN_NOF_TC_CB_SIZES; idx++) {
        int k = srsran_cbsegm_cbsize(idx);
        if (k > JOIN_BITS) break;
        sizes++;
        for (int v = 0; v < VECTOR_COUNT; v++) {
            synth(k, v);
            int decision = baseline(SOLO_ARENA);
            CHECK(baseline(SOLO_OWN) == decision);
            vectors++;
            if (decision) good++; else rejected++;
            for (int i = 0; i < 2; i++) {
                enum solo_origin route = i ? SOLO_OWN : SOLO_ARENA;
                previous(route, decision);
                prepare(route, ROOM);
                shadow_run(route, route, decision, 1);
                CHECK(!failed && released == ends[allocations - 1]);
                if (v == GOOD) capacities(route, decision);
            }
        }
    }
    CHECK(sizes && test_k == JOIN_BITS && good && rejected);
    printf("ABI %u bits  K %u  vectores %u  CRC si %u no %u  identidades %u  "
           "rechazos anteriores sin bloque %u\n", HOST_BITS, sizes, vectors, good,
           rejected, 2 * vectors, vectors);
    printf("Limites  entrada %u  decodificador %u  internos %u  exactos %u\n",
           short_input, short_decoder, short_internal, exact);
}

/* Todas estas salidas deben ocurrir antes siquiera de reservar el primer byte. */
static void preconditions(enum solo_origin route)
{
    int bad_sizes[] = {-8, 0, 24, 41, JOIN_BITS + 8, INT32_MAX};
    uint8_t *out = output + GUARD;
    const int k = test_k;
    for (int i = 0; i < (int)(sizeof bad_sizes / sizeof *bad_sizes); i++) {
        prepare(route, ROOM);
        probe(llr, bad_sizes[i], out, SIZE_MAX, route, SOLO_UNKNOWN, -SOLO_ARGS, 0);
    }
    prepare(route, ROOM);
    CHECK(solo_decode(llr, k, out, JOIN_BYTES, route, NULL) == -SOLO_ARGS);
    CHECK(!allocations && !calls && !exchanges && filled(output, sizeof output, POISON));
    counters();
    prepare(route, ROOM);
    probe(NULL, k, out, JOIN_BYTES, route, SOLO_UNKNOWN, -SOLO_ARGS, 0);
    prepare(route, ROOM);
    probe(llr, k, NULL, JOIN_BYTES, route, SOLO_UNKNOWN, -SOLO_ARGS, 0);
    prepare(route, ROOM);
    probe(llr, k, out, k / 8 - 1, route, SOLO_UNKNOWN, -SOLO_ARGS, 0);
    prepare(route, ROOM);
    probe(llr, k, (uint8_t *)(llr + 3 * (k + 4)) - 1, JOIN_BYTES,
          route, SOLO_UNKNOWN, -SOLO_ARGS, 0);
    prepare(route, ROOM);
    probe((void *)arena.data, k, out, JOIN_BYTES, route, SOLO_UNKNOWN, -SOLO_ARGS, 0);
    prepare(route, ROOM);
    probe(llr, k, arena.data, JOIN_BYTES, route, SOLO_UNKNOWN, -SOLO_ARGS, 0);
    if (route == SOLO_OWN) {
        prepare(route, ROOM);
        probe((void *)si_decoder, k, out, JOIN_BYTES, route, SOLO_UNKNOWN, -SOLO_ARGS, 0);
        prepare(route, ROOM);
        probe(llr, k, (void *)si_decoder, JOIN_BYTES, route, SOLO_UNKNOWN, -SOLO_ARGS, 0);
    }
    prepare(route, ROOM);
    arena.data = NULL;
    shadow_run(route, SOLO_UNKNOWN, -SOLO_INPUT, 0);
    prepare(route, 0);
    shadow_run(route, SOLO_UNKNOWN, -SOLO_INPUT, 0);
    prepare(route, ROOM);
    arena.used = 17;
    shadow_run(route, SOLO_UNKNOWN, -SOLO_BUSY, 0);
    CHECK(!allocations && !exchanges);
    prepare(route, ROOM);
    dual_submit++;
    shadow_run(route, SOLO_UNKNOWN, -SOLO_ACTIVE, 0);
    CHECK(!allocations && !exchanges);
    void **active[] = {&quality_current, &smooth_current, &late_current, &epoch_current};
    for (int i = 0; i < (int)(sizeof active / sizeof *active); i++) {
        prepare(route, ROOM);
        *active[i] = &case_id;
        shadow_run(route, SOLO_UNKNOWN, -SOLO_ACTIVE, 0);
        CHECK(!allocations && !exchanges);
    }
}

/* Exigir procedencia, alineacion y separacion antes de entrar al turbo. */
static void reservations(enum solo_origin route)
{
    prepare(route, ROOM);
    shadow_run(SOLO_UNKNOWN, route, -SOLO_ORIGIN, 0);
    prepare(route, ROOM);
    shadow_run(route == SOLO_OWN ? SOLO_ARENA : SOLO_OWN, route, -SOLO_ORIGIN, 0);
    prepare(route, ROOM);
    shadow_run((enum solo_origin)3, route, -SOLO_ORIGIN, 0);
    for (int offset = 1; offset < 16; offset++) {
        prepare(route, ROOM);
        arena.data += offset;
        shadow_run(route, SOLO_UNKNOWN, -SOLO_INPUT, 0);
        if (route == SOLO_OWN) {
            prepare(route, ROOM);
            si_decoder = (void *)(own + GUARD + offset);
            shadow_run(route, SOLO_UNKNOWN, -SOLO_DECODER, 0);
        }
    }
    if (route == SOLO_OWN) {
        prepare(route, ROOM);
        si_decoder = (void *)(arena.data + GUARD);
        shadow_run(route, SOLO_UNKNOWN, -SOLO_DECODER, 0);
    } else {
        prepare(route, ROOM);
        inject = OFFSET_DECODER;
        shadow_run(route, SOLO_UNKNOWN, -SOLO_DECODER, 0);
        prepare(route, ROOM);
        inject = OVERLAP_DECODER;
        shadow_run(route, SOLO_UNKNOWN, -SOLO_DECODER, 0);
        /* Si la primaria no obtiene la reserva tampoco puede certificar origen. */
        prepare(route, ROOM);
        int crc = -1;
        CHECK(!primary_decode(test_k, llr, output + GUARD, &crc, NULL));
        CHECK(recorded == route && allocations > 1);
        size_t short_capacity = ends[1] - 1;
        prepare(route, short_capacity);
        CHECK(primary_decode(test_k, llr, output + GUARD, &crc, NULL) == -ENOMEM);
        CHECK(failed && iteration == UINT32_MAX && recorded == SOLO_UNKNOWN);
        CHECK(filled(output, sizeof output, POISON) && !system_attempts);
    }
}

/* Conservar las dos posibilidades de CRC al perturbar los contadores. */
static void negatives(void)
{
    unsigned start = case_id;
    for (int i = 0; i < 2; i++) {
        enum solo_origin route = i ? SOLO_OWN : SOLO_ARENA;
        synth(JOIN_BITS, GOOD);
        preconditions(route);
        reservations(route);
        for (int pass = 0; pass < 2; pass++) {
            synth(JOIN_BITS, pass ? SECOND_CALL : WRONG_CRC);
            for (int fault = STOPPED; fault <= RESTORE; fault++) {
                prepare(route, ROOM);
                inject = (enum injection)fault;
                shadow_run(route, route, fault == RESTORE ? -SOLO_RESTORE : -SOLO_TURBO, 1);
                CHECK(!failed);
            }
        }
    }
    printf("Controles de argumentos, origen, trabajadores, reservas y errores %u\n", case_id - start);
}

/* No resetear entre llamadas. La reserva propia persiste desde que aparece.
 * Un fallo antes de aceptar un CRC no debe contaminar la siguiente entrada. */
static void sequence(void)
{
    const int modes[] = {GOOD, WRONG_CRC, SECOND_CALL, ALL_ZERO, SECOND_CALL, GOOD, WRONG_CRC, GOOD};
    const unsigned n = sizeof modes / sizeof *modes;
    prepare(SOLO_ARENA, ROOM);
    memset(arena.data, 0, ROOM);
    for (unsigned i = 0; i < n; i++) {
        if (i == n / 2) {
            si_decoder = (void *)(own + GUARD);
            test_route = SOLO_OWN;
        }
        synth(JOIN_BITS, modes[i]);
        int result = modes[i] == GOOD ? 1 : modes[i] == SECOND_CALL ? 2 : 0;
        inject = (i == 2 || i == 5) ? BAD_CALLS : NORMAL;
        enum solo_origin route = (enum solo_origin)test_route, shadow = SOLO_UNKNOWN;
        allocations = exchanges = calls = failed = 0;
        memset(output, POISON, sizeof output);
        int actual = solo_decode(llr, test_k, output + GUARD, JOIN_BYTES, route, &shadow);
        CHECK(actual == (inject == NORMAL ? result : -SOLO_TURBO));
        CHECK(shadow == route && calls == 1 && !failed && !arena.used);
        CHECK(arena.data == bank + GUARD && arena.capacity == ROOM && filled(arena.data, ROOM, 0));
        CHECK(actual < 0 ? filled(output + GUARD, JOIN_BYTES, 0) :
                           !memcmp(output + GUARD, expected, JOIN_BYTES));
        CHECK(si_decoder == (route == SOLO_OWN ? (void *)(own + GUARD) : NULL));
        CHECK(filled(own + GUARD, sizeof *si_decoder, si_decoder ? 0 : POISON));
        counters();
    }
    printf("Secuencia sin reinicio %u  peticiones de memoria al sistema %u\n", n, system_attempts);
}

int main(void)
{
    equivalence();
    negatives();
    sequence();
    puts("PASS SOLOARENA PHY sintetico en PC");
    return 0;
}
