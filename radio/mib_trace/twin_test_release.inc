/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Extender el banco del turbo con todas las salidas de SI del instrumento. */
#define main soloarena_tests
#include "soloarena_tests.inc"
#undef main

#define DL_COLD
enum { PCI = 0, FOUR_PORTS = 1, NSYM = 14, NCRS = 100 };
typedef struct { float re, im; } cplxf;
#include "si_types.inc"

enum si_mode { FAILED_GRANT, MISSING, NO_CFI, TINY, NO_ROOM, BAD_TURBO, EXHAUSTED, ACCEPTED };
enum ownership { RETAINED, CREATED, FALLBACK };
static int scenario, owner, attempts, checked_release;
static void *last_control, *last_grant;
static struct smooth_row smooth;
static struct late_row late;

/* Entregar memoria propia solo en la variante correspondiente. */
static void *try_own(size_t boundary, size_t bytes)
{
    ++attempts;
    CHECK(boundary == 16 && bytes >= sizeof *si_decoder && bytes % boundary == 0);
    return owner == FALLBACK ? NULL : own + GUARD;
}

/* Una asignacion local y un prefijo de arena no nulo simulan trabajo previo. */
static int pdcch_dl_grant(const uint32_t *words, int n, int start, int sf, int *cfi,
                          uint16_t rnti, struct esp_sdr_rar_dl_grant *grant,
                          struct dl_control_crs *control)
{
    CHECK(words && n == 1 && !start && sf == 5 && rnti == 0xffff);
    CHECK(control->decoder == si_decoder && !!si_decoder == (owner != FALLBACK));
    CHECK(pusch_arena_alloc(19) == arena.data);
    memset(control->h0, 0x11, sizeof control->h0);
    memset(control->h1, 0x22, sizeof control->h1);
    last_control = control;
    last_grant = grant;
    *grant = (struct esp_sdr_rar_dl_grant){.K=512, .rb_start=5, .nprb=6, .rv=2};
    *cfi = scenario == NO_CFI ? 0 : 1;
    return scenario == FAILED_GRANT ? -EINVAL : scenario != MISSING;
}

/* Las reservas rebobinadas quedan envenenadas hasta que SI devuelve la arena. */
static int pdsch_decode(const uint32_t *words, int n, int start, int sf, int rb,
                        int nr, int rv, int cfi, uint32_t cinit, int k, int e,
                        uint8_t *out, int *crc, const struct dl_control_crs *control)
{
    CHECK(words && n == 1 && start == 0 && sf == 5 && rb == 5 && nr == 6 && rv == 2);
    CHECK(cfi == 1 && cinit && k == 512 && e == 1632 && control->gap);
    CHECK(smooth.err && (late.flags & LATE_ERR));
    size_t before = pusch_arena_mark();
    if (scenario == NO_ROOM) {
        CHECK(!pusch_arena_alloc((uint32_t)arena.capacity));
        return -ENOMEM;
    }
    void *p = pusch_arena_alloc(27);
    CHECK(p);
    memset(p, 0x42, 27);
    pusch_arena_rewind(before);
    control->gap->turbo = true;
    if (scenario == BAD_TURBO) return -EDOM;
    *crc = scenario == ACCEPTED;
    control->gap->accepted = *crc ? 8 : 0;
    memset(out, 0x36, k / 8);
    return 0;
}

/* Comprobar la memoria automatica antes de que expire su tiempo de vida. */
static void observe_clear(void *p, size_t n)
{
    batch_erase(p, n);
    CHECK(filled(p, n, 0));
    if (p == last_control) {
        CHECK(n == sizeof(struct dl_control_crs));
        ++checked_release;
    } else if (p == last_grant) {
        CHECK(n == sizeof(struct esp_sdr_rar_dl_grant));
        ++checked_release;
    }
}
#define batch_erase observe_clear
#define aligned_alloc try_own
#define smooth_current (&smooth)
#define late_current (&late)
#include "si.inc"
#undef late_current
#undef smooth_current
#undef aligned_alloc
#undef batch_erase

/* Cada caso parte de memoria marcada y comprueba hasta el ultimo octeto. */
static void release_case(size_t capacity)
{
    prepare(owner == RETAINED ? SOLO_OWN : SOLO_ARENA, capacity);
    checked_release = attempts = 0;
    quality_current = &case_id;
    memset(&smooth, 0, sizeof smooth);
    memset(&late, 0, sizeof late);
    memset(&gap_session, 0, sizeof gap_session);
    memset(&cost_session, 0, sizeof cost_session);
    public_grants = 0;
    uint32_t zero = 0;
    int result = esp_sdr_si_from_capture(&zero, 1, 0, 5, output + GUARD, scenario == TINY ? 63 : 64);
    const int answers[] = {-EINVAL, 0, 0, -ENOSPC, -ENOMEM, -EDOM, 0, 61};
    CHECK(result == answers[scenario] && attempts == (owner != RETAINED));
    CHECK(failed == (scenario == NO_ROOM) && !system_attempts);
    CHECK(public_grants == (unsigned)(scenario >= TINY) && public_grants == gap_session.grants);
    CHECK(gap_session.pre == (unsigned)(scenario == TINY || scenario == NO_ROOM));
    CHECK(gap_session.turbo == (unsigned)(scenario == BAD_TURBO));
    CHECK(gap_session.exhausted == (unsigned)(scenario == EXHAUSTED));
    CHECK(gap_session.accepted[7] == (unsigned)(scenario == ACCEPTED));
    CHECK(checked_release == 2 && arena.capacity == capacity && !arena.used);
    CHECK(arena.data == bank + GUARD && filled(arena.data, capacity, 0));
    CHECK(filled(bank, GUARD, POISON));
    CHECK(filled(arena.data + capacity, sizeof bank - GUARD - capacity, POISON));
    CHECK(si_decoder == (owner == FALLBACK ? NULL : (void *)(own + GUARD)));
    CHECK(filled(own, GUARD, POISON) && filled(own + sizeof own - GUARD, GUARD, POISON));
    CHECK(filled(own + GUARD, sizeof *si_decoder, owner == FALLBACK ? POISON : 0));
    CHECK(filled(output, GUARD, POISON) && filled(output + GUARD, 64,
          scenario >= EXHAUSTED ? 0x36 : POISON));
    CHECK(filled(output + GUARD + 64, sizeof output - GUARD - 64, POISON));
    batch_erase(output + GUARD, 64);
    quality_current = NULL;
    last_control = last_grant = NULL;
}

int main(void)
{
    CHECK(!soloarena_tests());
    unsigned runs = 0;
    for (owner = RETAINED; owner <= FALLBACK; ++owner)
        for (scenario = FAILED_GRANT; scenario <= ACCEPTED; ++scenario) {
            release_case(61);
            release_case(PUSCH_ARENA_BYTES);
            runs += 2;
        }
    printf("PASS limpieza SI salidas=%u\n", runs);
    return 0;
}
