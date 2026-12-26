/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Banco local de transferencia y cableado. No se integra en la imagen. */
#ifdef NDEBUG
#error No se puede omitir ninguna comprobacion del banco
#endif
#include <stdint.h>
#include <stdlib.h>
#include <stdbool.h>
#include <limits.h>
#include <string.h>
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <errno.h>
#define ESP_SDR_RAR_CRC_BYTES 3
static float g_x0[2048 + 4], g_x1[2048 + 4];
static int si_used_cfi;
/* Solo se simulan tiempo, prefijo y UPER. La cabecera del receptor aporta
 * las estructuras y funciones de emparejado y los dos emisores completos. */
static int prefix_rc, parse_rc;
static uint64_t ticks, clock_ticks;
static uint64_t sdr_cycles64(void)
{
    clock_ticks += ticks;
    return clock_ticks;
}
struct sib1_info {
    int n;
};
static int sib1_cell(const uint8_t *p, int n, struct sib1_info *s)
{
    assert(p && n > 0 && s);
    return prefix_rc;
}
static int probe_parse(const uint8_t *p, int n)
{
    assert(p && n > 0);
    return parse_rc;
}
static void vTaskDelay(int n)
{
    assert(n == 1);
}
/* El segundo calculo en Python contrasta el resultado con zlib. */
static uint32_t esp_rom_crc32_le(uint32_t crc, const uint8_t *p, size_t n)
{
    uint32_t acc = ~crc;
    while (n--) {
        acc ^= *p++;
        for (int j = 0; j < 8; j++)
            acc = (acc >> 1) ^ ((acc & 1) ? 0xedb88320u : 0);
    }
    return ~acc;
}

/* En MSVC la advertencia C5287 persiste en dos comprobaciones estaticas
 * de constantes entre enumeraciones incluso con conversion explicita. */
#pragma warning(push)
#pragma warning(disable : 5287)
#include "transfer_app.inc"
#pragma warning(pop)

_Static_assert(sizeof(void *) * CHAR_BIT == HOST_BITS, "ABI inesperada");

/* El banco PHY prueba el turbo real. Aqui se controla su respuesta para
 * inyectar resultados y comprobar su transferencia sin depender del CRC. */
typedef struct {
    int number;
} srsran_tdec_t;
static srsran_tdec_t own = {1}, arena = {2};
struct pusch_workspace {
    uint8_t *data;
    size_t capacity, used;
};
struct ctrl {
    srsran_tdec_t *decoder;
    struct pusch_workspace turbo_workspace;
};
struct gap_block {
    bool turbo, stopped;
    unsigned accepted;
};
static int fail_alloc, allocs, turbo_error, turbo_stopped;
static int fake_call, diff_byte, probe_calls;
static enum solo_origin fake_shadow;
static void *pusch_arena_alloc(size_t n)
{
    assert(n == sizeof arena);
    allocs++;
    return fail_alloc ? NULL : &arena;
}
static struct pusch_workspace pusch_arena_exchange(struct pusch_workspace work)
{
    return work;
}
static int pdsch_turbo(struct gap_block *gap, srsran_tdec_t *tdec, int16_t *demi, int k,
                       uint8_t *out, int *crc_ok)
{
    assert(tdec && demi && out && crc_ok);
    if (solo_active && solo_active->origin && phase_count > ANCHOR_CAL && join_state.second)
        assert(solo_active->origin == tdec->number);
    memset(out, 0x66, k / 8);
    *crc_ok = gap && gap->accepted;
    if (gap)
        gap->stopped = turbo_stopped;
    return turbo_error;
}
int solo_decode(int16_t *llr, int k, uint8_t *out, size_t capacity, enum solo_origin primary,
                enum solo_origin *shadow)
{
    assert(llr == join_soft && k > 24 && k <= JOIN_BITS && out && capacity == JOIN_BYTES);
    *shadow = fake_shadow;
    probe_calls++;
    memset(out, 0x66, k / 8);
    if (diff_byte >= 0)
        out[diff_byte] ^= 0x20;
    return fake_call;
}
static int get_primary(struct ctrl *control, struct gap_block *gap, int16_t *demi, int K, int rv,
                       int subframe, uint8_t *out)
{
    int crc = 0;
    int *crc_ok = &crc;
    bool borrowed = false;
    struct pusch_workspace saved;
#include "transfer_primary.inc"

    return result;
}
static struct phase_row rows[PHASE_CAPACITY];
static struct solo_primary sample;
static int16_t first[JOIN_VALUES], second[JOIN_VALUES], frozen[JOIN_VALUES];
static int equal_bytes(const void *ptr, size_t n, uint8_t val)
{
    const uint8_t *p = ptr;
    while (n--)
        if (*p++ != val)
            return 0;
    return 1;
}
/* Mantener centinelas tras las ultimas regiones y verificar tambien LATE. */
static void setup(int mode)
{
    memset(g_x0, 0, sizeof g_x0);
    memset(g_x1, 0, sizeof g_x1);
    memset(rows, 0, sizeof rows);
    memset(join_rows, 0, sizeof join_rows);
    anchor_run = (struct anchor_sweep *)(void *)g_x1;
    quality_rows = anchor_run->rows;
    phase_rows = rows;
    late_rows = (struct late_row *)(void *)((uint8_t *)g_x0 + LATE_OFFSET);
    join_soft = (int16_t *)(void *)g_x0;
    phase_count = PHASE_CAPACITY;
    phase_mode = mode;
    si_used_cfi = 2;
    memset(solo_masks() + SO1_GROUPS, 0x7b, sizeof g_x1 - SOLO_MASKS - SO1_GROUPS);
    memset(solo_times() + SOLO_TICKS * SOLO_PAIRS, 0x7c,
           sizeof g_x0 - SOLO_TIMES - SOLO_TICKS * SOLO_PAIRS);
    solo_clear();
}
static void guards(void)
{
    assert(equal_bytes(solo_masks() + SO1_GROUPS, sizeof g_x1 - SOLO_MASKS - SO1_GROUPS, 0x7b));
    assert(equal_bytes(solo_times() + SOLO_TICKS * SOLO_PAIRS,
                       sizeof g_x0 - SOLO_TIMES - SOLO_TICKS * SOLO_PAIRS, 0x7c));
    assert(equal_bytes(late_rows, LATE_BYTES, 0));
}
/* La misma geometria de cada fase se conserva en ambas paridades. */
static void prepare(int pair, int k, int used, int trusted, int accept, int origin)
{
    int i = ANCHOR_CAL + 2 * pair + 1;
    join_reset();
    for (int z = i - 1; z <= i; z++) {
        int phase = 2 * (phase_mode - 2) + 4 * (z & 1);
        rows[z] = (struct phase_row){.ok = 1,
                                     .work = 1,
                                     .grant = 1,
                                     .step = 2,
                                     .dt = 8200000 + z,
                                     .phase = (int8_t)phase,
                                     .rv = (int8_t)join_rv(phase),
                                     .arm = (uint8_t)(phase_mode - 2)};
        join_rows[z] = (struct join_result){.mix = 1, .trust = 1};
        quality_rows[z] = (struct quality_row){.cfi = 2, .rb = 0, .nr = 50, .k = k};
    }
    rows[i].crc = rows[i].uper = (accept != 0);
    join_rows[i].accepted = (accept != 0);
    join_rows[i].used = (uint8_t)used;
    join_rows[i].trust = (uint8_t)trusted;
    sample = (struct solo_primary){.iteration = accept,
                                   .origin = origin,
                                   .prefix = (accept != 0),
                                   .k = k,
                                   .rv = rows[i].rv,
                                   .len = accept ? k / 8 - 3 : 0};
    memset(sample.payload, 0x66, k / 8);
    join_state.k = used ? k : 0;
    join_state.second = true;
    fake_call = accept;
    fake_shadow = origin;
    prefix_rc = parse_rc = probe_calls = 0;
    ticks = 1;
    diff_byte = -1;
    memset(join_soft, 0x4a, 3 * (k + 4) * sizeof *join_soft);
}
static void check_pair(int pair, int flags, unsigned detail, int temp)
{
    uint8_t *p = solo_times() + pair * SOLO_TICKS;
    assert(solo_flags()[pair] == flags);
    assert((unsigned)(p[0] + 256U * p[1] + 65536U * p[2]) == detail);
    assert(((solo_masks()[pair / 6] >> (pair % 6)) & 1) == temp);
    guards();
}
/* Probar todos los limites en octetos de JOIN. Se mide el transporte de
 * los componentes y la saturacion, no la validez de K para el turbo LTE. */
static void test_primary(void)
{
    unsigned cases = 0, components = 0;
    for (int mode = 2; mode <= 3; mode++)
        for (int origin = 1; origin <= 2; origin++)
            for (int combined = 0; combined <= 1; combined++)
                for (int k = 32; k <= JOIN_BITS; k += 8) {
                    setup(mode);
                    int i = 9, n = 3 * (k + 4), it = (k / 8) % 9;
                    prepare(0, k, combined, 1, it, origin);
                    join_reset();
                    join_rows[i].used = 0;
                    sample = (struct solo_primary){0};
                    for (int p = 0; p < n; p++) {
                        static const int16_t palette[] = {32767, -32768, 0,     -1,    1,
                                                          31782, -31055, 27777, -22456};
                        first[p] = palette[p % 9];
                        frozen[p] = second[p] = palette[(p / 9) % 9];
                    }
                    if (combined) {
                        phase_count = i;
                        join_state.current = &join_rows[i - 1];
                        solo_active = NULL;
                        assert(!sib_pair_llr(first, k, rows[i - 1].rv, 3 - origin));
                        assert(join_state.k == k && !memcmp(first, join_soft, n * sizeof *first));
                    }
                    phase_count = i + 1;
                    join_state.current = combined ? &join_rows[i] : NULL;
                    join_state.second = true;
                    solo_active = &sample;
                    struct ctrl c = {.decoder = origin == 1 ? &own : NULL};
                    struct gap_block gap = {.accepted = it};
                    allocs = 0;
                    assert(!get_primary(&c, &gap, second, k, rows[i].rv, 5, sample.payload));
                    assert(allocs == (origin == 2) && gap.turbo && sample.origin == origin);
                    assert(sample.k == k && sample.rv == rows[i].rv &&
                           sample.iteration == (unsigned)it);
                    assert(join_rows[i].used == combined &&
                           !memcmp(frozen, join_soft, n * sizeof *frozen));
                    for (int p = 0; p < n; p++) {
                        int x = frozen[p] + (combined ? first[p] : 0);
                        if (x > 32767)
                            x = 32767;
                        if (x < -32768)
                            x = -32768;
                        assert(second[p] == x);
                    }
                    sample.prefix = it != 0;
                    sample.len = it ? k / 8 - 3 : 0;
                    solo_active = NULL;
                    join_state.current = NULL;
                    ticks = (k == JOIN_BITS ? 0xffffffU : 1U);
                    solo_finish(i, true, &sample);
                    assert(probe_calls == 1);
                    check_pair(0, (it ? it | 48 : 9) | ((!combined || it) ? 64 : 0),
                               (unsigned)ticks, origin == 2);
                    assert(equal_bytes(join_soft, n * sizeof *join_soft, 0));
                    cases++;
                    components += n;
                }
    fprintf(stderr, "real primary transfer and saturation cases=%u components=%u\n", cases,
            components);
    setup(2);
    prepare(0, 72, 0, 1, 3, 1);
    struct ctrl c = {0};
    struct gap_block gap = {.accepted = 3};
    phase_count = 10;
    solo_active = &sample;
    fail_alloc = 1;
    sample.origin = SOLO_UNKNOWN;
    assert(get_primary(&c, &gap, second, 72, 3, 5, sample.payload) == -ENOMEM &&
           sample.origin == SOLO_UNKNOWN);
    fail_alloc = 0;
    for (int z = 0; z < 2; z++) {
        turbo_error = z ? -1 : 0;
        turbo_stopped = !z;
        assert(get_primary(&c, &gap, second, 72, 3, 5, sample.payload) == turbo_error);
        assert(sample.iteration == UINT32_MAX && sample.origin == SOLO_ARENA);
    }
    turbo_error = turbo_stopped = 0;
    sample.origin = SOLO_UNKNOWN;
    assert(!get_primary(&c, &gap, second, 72, 3, 6, sample.payload) &&
           sample.origin == SOLO_UNKNOWN);
    assert(!get_primary(&c, NULL, second, 72, 3, 5, sample.payload) &&
           sample.origin == SOLO_UNKNOWN);
    solo_active = NULL;
}

/* Forzar causas y errores de identidad incluso en el ultimo byte del CRC. */
static void test_faults(void)
{
    setup(2);
    for (int origin = 1; origin <= 2; origin++)
        for (int cause = 1; cause <= 13; cause++) {
            prepare(0, 1024, 0, 1, 5, origin);
            switch (cause) {
            case 1:
                sample.k = INT_MAX;
                break;
            case 2:
                quality_rows[9].invalid = 1;
                break;
            case 8:
                fake_shadow = 3 - origin;
                fake_call = -8;
                break;
            case 11:
                parse_rc = -1;
                break;
            case 12:
                diff_byte = 127;
                break;
            case 13:
                ticks = 1ULL << 24;
                break;
            default:
                fake_call = -cause;
                fake_shadow = cause <= 7 ? 0 : origin;
                break;
            }
            solo_finish(9, true, &sample);
            check_pair(0, 138, cause + 256U * origin + 65536U * (cause <= 2 ? 0 : fake_shadow), 0);
            assert(equal_bytes(join_soft, JOIN_VALUES * sizeof *join_soft, 0));
        }
    for (int z = 0; z < 17; z++) {
        prepare(0, 64, 1, 1, 1, 2);
        int cause = 1, shadow = 0;
        switch (z) {
        case 0:
            sample.iteration = 9;
            break;
        case 1:
            sample.k = 16;
            break;
        case 2:
            sample.rv = -1;
            cause = 2;
            break;
        case 3:
            rows[8].crc = 1;
            cause = 2;
            break;
        case 4:
            rows[9].dt = 0;
            cause = 2;
            break;
        case 5:
            rows[9].step = 3;
            cause = 2;
            break;
        case 6:
            join_state.k = 56;
            cause = 2;
            break;
        case 7:
            sample.origin = 0;
            cause = 8;
            shadow = 2;
            break;
        case 8:
            fake_shadow = 0;
            cause = 8;
            break;
        case 9:
            fake_call = 9;
            cause = 9;
            shadow = 2;
            break;
        case 10:
            sample.prefix = 0;
            cause = 11;
            break;
        case 11:
            prefix_rc = -1;
            cause = 11;
            shadow = 2;
            break;
        case 12:
            diff_byte = 0;
            cause = 12;
            shadow = 2;
            break;
        case 13:
            ticks = 0;
            cause = 13;
            shadow = 2;
            break;
        case 14:
            ticks = UINT64_MAX;
            cause = 13;
            shadow = 2;
            break;
        case 15:
            join_rows[9].used = 0;
            fake_call = 2;
            cause = 12;
            shadow = 2;
            break;
        case 16:
            rows[9].uper = 0;
            cause = 11;
            break;
        }
        solo_finish(9, true, &sample);
        check_pair(0, 138, cause + 256U * sample.origin + 65536U * shadow, 0);
    }
    for (int b = 0; b < 128; b++) {
        prepare(0, 1024, 0, 1, 0, 1);
        diff_byte = b;
        solo_finish(9, true, &sample);
        check_pair(0, 138, 12 + 256U + 65536U, 0);
    }
    for (int a = 0; a <= 8; a++)
        for (int b = 0; b <= 8; b++) {
            prepare(0, 1024, 1, 1, a, 2);
            fake_call = b;
            if (!a || !b)
                diff_byte = 0;
            solo_finish(9, true, &sample);
            check_pair(0, (b ? b | 48 : 9) | ((a && b) ? 64 : 0), 1, 1);
        }
    prepare(0, 64, 0, 0, 0, 2);
    solo_finish(9, false, &sample);
    check_pair(0, 0, 0, 0);
    assert(!probe_calls);
    assert(!solo_emit(8, 0) && !solo_emit(0, 2));
    solo_masks()[0] = 64;
    assert(!solo_emit(0, 0));
    solo_masks()[0] = 0;
    rows[8].ok = 2;
    assert(!solo_emit(0, 0));
    fprintf(stderr, "faults=26 secondary=17 crc_identity=128 call_pairs=81 layout=%d/%d/%d\n",
            SOLO_TIMES, SOLO_FLAGS, SOLO_MASKS);
}
/* El instante de paso de temporal a propio recorre todas las posiciones
 * con huecos intermedios. Los dos ultimos casos deben cerrar con error. */
static void test_reports(void)
{
    for (int mode = 2; mode <= 3; mode++)
        for (int threshold = 0; threshold <= 50; threshold++) {
            setup(mode);
            for (int q = 0; q < 48; q++) {
                int use = q % 8 != 0 && q % 8 != 2 && q % 5 != 1;
                int origin = q < threshold ? 2 : 1;
                int accepted = (q + mode) % 9;
                if (threshold == 49)
                    origin = (q == 47 ? 2 : 1);
                prepare(q, 80, use, 1, accepted, origin);
                ticks = 0x012345 + q;
                if (threshold == 50) {
                    if (q == 0)
                        fake_call = -7, fake_shadow = 0;
                    if (q == 2)
                        fake_call = -8, fake_shadow = 1;
                    if (q == 4)
                        ticks = 0;
                }
                solo_finish(9 + 2 * q, true, &sample);
            }
            printf("RUN %d %d\n", mode, threshold);
            solo_report();
            guards();
            assert(equal_bytes(solo_flags(), 48, 0));
            assert(equal_bytes(solo_masks(), 8, 0));
            assert(equal_bytes(solo_times(), 144, 0));
            for (unsigned round = 0; round < 2; round++)
                for (int i = 0; i < PHASE_CAPACITY; i++)
                    assert(y1_emit(i, round));
        }
    setup(2);
    phase_count = 103;
    solo_masks()[1] = 4;
    printf("PARTIAL\n");
    solo_report();
    assert(equal_bytes(solo_masks(), 8, 0));
    guards();
    phase_count = PHASE_CAPACITY;
    /* Cubrir aparte toda combinacion de bits sin atribuirle un barrido. */
    for (unsigned mask = 0; mask < 64; mask++) {
        for (int g = 0; g < 8; g++) {
            solo_masks()[g] = mask;
            for (int i = 0; i < 6; i++) {
                int q = 6 * g + i;
                solo_flags()[q] = (mask >> i & 1) ? 9 : 0;
                solo_times()[3 * q] = solo_flags()[q] ? 0xaa : 0;
            }
            assert(solo_emit(g, 0));
            assert(solo_emit(g, 1));
        }
    }
}
int main(void)
{
    test_primary();
    test_faults();
    test_reports();
    return 0;
}
