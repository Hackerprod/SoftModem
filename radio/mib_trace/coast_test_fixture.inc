/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Servicios simulados para el banco de la aplicacion. La palabra de cada
 * posicion es un sello inerte y permite detectar cambios de captura entre rutas. */
struct reuse_row reuse_rows[2];
struct span_bank_stats span_stats;
struct scratch_pool_stats scratch_stats;
unsigned dual_submit, dual_join, dual_busy, dual_stack;
static unsigned grants_pc, saved_pc, saves, restores;
static bool saved_active, scratch_live;
static size_t used_pc;
static uint32_t stamp_pc[PHASE_CAPACITY];
static float current_cfo, initial_cfo;
static int cfi_calls, si_calls, mask_calls;
static int computed[2], before_turbo, opens, closes;
static int primary_grants, primary_crc, primary_expected_cfi, primary_expected_rv;
static struct cfi_pair primary_raw;

/* El aislamiento de sched cubre el contador sintetico de SI. Los contadores
 * de ambas mascaras y la reserva se vigilan por separado y no se guardan aqui. */
void sched_save(void)
{
    assert(!saved_active && scratch_live && position >= 8);
    saved_pc = grants_pc;
    saved_active = true;
    ++saves;
}
void sched_restore(void)
{
    assert(saved_active && scratch_live);
    saved_active = false;
    grants_pc = saved_pc;
    saved_pc = 0;
    ++restores;
}
static size_t pusch_arena_mark(void) { return used_pc; }
void scratch_open(void)
{
    assert(!scratch_live && !join_soft && !opens++);
    scratch_live = true;
    scratch_stats = (struct scratch_pool_stats){.calls=1, .got=3, .bytes=3*8192, .ready=1};
}
void scratch_close(void)
{
    assert(scratch_live && !twin_active && !join_state.current && !join_state.k);
    assert(!closes++ && !saved_active && !used_pc);
    scratch_live = false;
    scratch_stats.freed = 3;
}

/* Los dos detectores y las dos decisiones deben recibir el mismo CFO.
 * Una segunda correccion resulta visible al usar un valor inicial no nulo. */
static float esp_sdr_dl_get_cfo(void) { return current_cfo; }
static void esp_sdr_dl_set_cfo(float x) { assert(isfinite(x)); current_cfo = x; }

/* Predecir el inicio desde el historial del estimulo y nunca desde COAST. */
static int expected_cp(int i, bool secondary)
{
    const int nominal = (8 * schedule[i].offset + 62) / 125;
    if (!secondary || schedule[i].lock || ((i - 8) % 12) < 2)
        return nominal + schedule[i].correction;
    for (int k = i - 1; k >= 8; --k)
        if (schedule[k].lock) return nominal + schedule[k].correction;
    return nominal;
}
static bool displaced(int i)
{
    return i >= 8 && expected_cp(i, false) != expected_cp(i, true);
}
static bool has_grant(int i, bool secondary)
{
    if (fault == EMPTY) return false;
    if (fault != HOLES) return true;
    if (i % 11 < 2 || i == 23 || i == 17) return false;
    if (displaced(i)) return secondary ? i % 3 != 0 : i % 3 != 1;
    return true;
}
static bool alternate(int i, bool secondary)
{
    return fault == GEOMETRY && secondary && displaced(i);
}
static int cfi_pc(int i, bool secondary)
{
    return alternate(i, secondary) ? 2 + (i & 1) : 1;
}
static int iteration_pc(int i, bool secondary)
{
    if (fault == BYTES) return i & 1 ? 0 : 8;
    if (secondary && displaced(i) && fault != IDENTITY)
        return (i * 2 + 1) % 9;
    return i % 9;
}
static int origin_pc(int i, bool secondary)
{
    if (fault == REVERSE && i == 103) return SOLO_ARENA;
    if (fault == ORIGIN) return i == 103 && secondary ? SOLO_OWN : SOLO_ARENA;
    if (fault == REVERSE) return SOLO_OWN;
    return phase_mode == 2 || i < 5 ? SOLO_ARENA : SOLO_OWN;
}

/* Cada llamada termina antes de observar el estado al inicio de la siguiente. */
static void balance_pc(int i)
{
    assert(!saved_active && !window_slot && !used_pc);
    assert(current_cfo == initial_cfo && saves == restores);
    if (timing_index >= 0 || i < 0) return;
    assert(cfi_calls == 1 + (i >= 8) && cfi_calls == si_calls && si_calls == mask_calls);
    assert(computed[0] == 1 && computed[1] == (i >= 8));
    assert(si_used_cfi == primary_expected_cfi && si_used_rv == primary_expected_rv);
    assert(!memcmp(&primary_raw, &unscaled, sizeof primary_raw));
    assert(!twin_active && !quality_current && !smooth_current && !late_current && !epoch_current);
    assert(grants_pc == (unsigned)primary_grants && !fallback && dual_on == 1);
    unsigned n = i + 1;
    assert(dual_submit == 2*n && dual_join == 2*n && !dual_busy && dual_stack == 4096);
    assert(span_stats.n == n && span_stats.ok == n && span_stats.clear == n);
    assert(span_stats.put == 3*n && span_stats.get == 3*n && !span_stats.err);
    assert(!span_stats.cmp && !span_stats.bad && !span_stats.orig);
    assert(span_stats.save == 5*n && span_stats.load == 7*n && span_stats.wipe == 11*n);
    for (unsigned sf = 0; sf < 2; ++sf) {
        struct reuse_row *r = &reuse_rows[sf];
        assert(r->calls == n && r->active == n && r->want2 == (22+sf)*n);
        assert(r->want3 == (47+sf)*n && r->used2 == r->want2 && r->used3 == r->want3);
        assert(!r->bad && !r->llr && !r->fail && !r->diff && !r->bins);
    }
    assert(turbo_calls - before_turbo == has_grant(i, false) + (i >= 8 && has_grant(i, true)) -
           (fault == DAMAGE && (i == 19 || i == 20)) - (fault == MASKS && i == 13));
    if (i >= 8) {
        assert(!join_rows[i].used && !join_rows[i].mix && !join_state.k && !join_state.current);
        assert(filled(twin_data()->circular, sizeof twin_data()->circular, 0));
    }
}
static bool capture(struct stats *s, uint64_t at, bool probe, struct esp_sdr_rx_burst *b,
                    uint64_t *t)
{
    position = phase_count - 1;
    balance_pc(position - 1);
    assert(!probe && !reporting && !ticks && position == s->si_pairs - 1);
    assert(at > now && (!position || at > last_deadline));
    if (!position) first_deadline = at;
    last_deadline = at;
    if (position >= 8) {
        assert(!join_state.current && !join_state.k && !join_rows[position].mix);
        assert(filled(twin_data()->circular, sizeof twin_data()->circular, 0));
    }
    stamp_pc[position] = 0x7a000000u + position;
    b->words = &stamp_pc[position];
    *t = midpoint_stamp(at);
    now = *t + ms;
    computed[0] = computed[1] = cfi_calls = si_calls = mask_calls = 0;
    before_turbo = turbo_calls;
    guards();
    return true;
}
static int esp_sdr_dl_refine_cp_status(const uint32_t *p, int n, int nominal,
                                       int span, bool option, bool *locked)
{
    assert(p == &stamp_pc[position] && n == burst_n && span == cp_span && !option);
    assert(!cfi_calls && !si_calls && !mask_calls);
    return midpoint_refine(nominal, locked);
}
static void inputs_pc(const uint32_t *p, int n, int cp)
{
    assert(p == &stamp_pc[position] && *p == 0x7a000000u + position && n == burst_n);
    assert(schedule[position].refined && cp == expected_cp(position, is_secondary));
    assert(cp >= 0 && cp <= 364 && current_cfo == initial_cfo + anchor_run->hz[position]);
    assert(!is_secondary || (position >= 8 && saved_active));
    assert((int)saved_active == is_secondary && scratch_live && !reporting && !ticks);
    assert(rows[position].phase == 2 * (phase_mode - 2) + 4 * (position % 2));
}
static int esp_sdr_cfi4(const uint32_t *p, int n, int cp, struct cfi_pair *vote)
{
    int i = position;
    int order = i < 8 ? 0 : ((0x6 >> (((i-8)/2) % 4)) & 1) ^ join_inverse ^ (i & 1);
    is_secondary = window_slot == 0;
    assert(is_secondary == (order ^ cfi_calls) && !computed[is_secondary]++);
    assert(is_secondary || window_slot == i+1);
    assert(cfi_calls == si_calls && si_calls == mask_calls);
    ++cfi_calls;
    inputs_pc(p, n, cp);
    int cfi = cfi_pc(i, is_secondary);
    *vote = (struct cfi_pair){cfi, 0, 0.875f, 0.125f, 0.2f};
    unscaled = (struct cfi_pair){cfi, 0, 0.75f, 0.25f, 0.15f};
    if (i % 7 == 2) vote->value = 0;
    if (i % 7 == 3) unscaled.value = 0;
    if (is_secondary && fault == DAMAGE) {
        if (i == 10) vote->value = 3;
        if (i == 11) unscaled.value = 3;
    }
    if (is_secondary && fault == IDENTITY) {
        if (i == 8) unscaled.score += 0.125f;
        if (i == 9) vote->margin += 0.25f;
        if (i == 10) unscaled.control_score += 0.5f;
    }
    if (!is_secondary) primary_raw = unscaled;
    return (fault == MASKS && !is_secondary && i == 13) ||
           (fault == DAMAGE && is_secondary && i == 19) ? -EINVAL : 0;
}

/* La ruta secundaria no puede usar el analizador global, JOIN o una tercera SI. */
#define probe_fast(...) abort()
#define pss_cfi(...) abort()
#define esp_sdr_dl_sync(...) (abort(), -1)
#define crs_cfi(...) (abort(), false)
#define probe_check(...) abort()
unsigned batch_mask(const uint32_t *p, int n, int cp, float cfo, int sf, unsigned *fallbacks)
{
    abort();
    return 0;
}

/* Un defecto por fila de B. La siguiente debe partir del contador de A intacto. */
static void fault_counts(unsigned *fallbacks)
{
    int i = position;
    struct reuse_row *r = &reuse_rows[i % 2];
    switch (i) {
        case 8: span_stats.n++; break;
        case 9: span_stats.ok--; break;
        case 10: span_stats.put--; break;
        case 11: span_stats.get++; break;
        case 12: span_stats.clear--; break;
        case 13: span_stats.err++; break;
        case 14: span_stats.cmp++; break;
        case 15: span_stats.bad++; break;
        case 16: span_stats.orig++; break;
        case 17: span_stats.save = 0; break;
        case 18: span_stats.load = 0; break;
        case 19: span_stats.wipe = 0; break;
        case 20: r->active--; break;
        case 21: r->calls++; break;
        case 22: r->fail++; break;
        case 23: r->bins++; break;
        case 24: r->diff++; break;
        case 25: r->llr++; break;
        case 26: r->bad++; break;
        case 27: r->used2--; break;
        case 28: r->used3++; break;
        case 29: r->used2 = r->want2 = 0; break;
        case 30: r->used3 = r->want3 = 0; break;
        case 31: r->used2 = r->want2 = 145; break;
        case 32: r->used3 = r->want3 = 145; break;
        case 33: dual_busy++; break;
        case 34: dual_submit = dual_join = 1; break;
        case 35: dual_stack = 0; break;
        case 36: (*fallbacks)++; break;
        case 37: dual_join--; break;
    }
}
void span_masks(const uint32_t *p, int n, int cp, float cfo, unsigned *fallbacks,
                unsigned *five, unsigned *six)
{
    inputs_pc(p, n, cp);
    assert(!twin_active && dual_on == 1 && cfo == current_cfo && !window_slot);
    assert(++mask_calls == si_calls && si_calls == cfi_calls);
    assert(fallbacks && !*fallbacks && scratch_stats.calls == 1 && scratch_stats.ready);
    int i = position;
    *five = si_used_cfi ? (1U << (si_used_cfi - 1)) : (unsigned)(i % 8);
    *six = 0;
    if (fault == MASKS && !is_secondary) {
        if (i == 10) *five = 2;
        if (i == 11) *six = 1;
        if (i == 12) *five = 8;
    }
    if (fault == DAMAGE && is_secondary) {
        if (i == 8) *five = 2;
        if (i == 9) *six = 1;
        if (i == 12) *five = 8;
    }
    ++span_stats.n;
    ++span_stats.ok;
    span_stats.put += 3;
    span_stats.get += 3;
    ++span_stats.clear;
    span_stats.save += 5;
    span_stats.load += 7;
    span_stats.wipe += 11;
    for (unsigned sf = 0; sf < 2; ++sf) {
        struct reuse_row *r = &reuse_rows[sf];
        ++r->calls;
        ++r->active;
        unsigned a = (is_secondary ? 34 : 22) + sf, b = (is_secondary ? 50 : 47) + sf;
        r->used2 += a;
        r->used3 += b;
        r->want2 += a;
        r->want3 += b;
    }
    dual_submit += 2;
    dual_join += 2;
    dual_stack = is_secondary ? 1736 : 4096;
    if (is_secondary && fault == COUNTERS) fault_counts(fallbacks);
}

/* Las medidas Q, SMT y LATE son distintas para revelar una seleccion de
 * campos equivocada. El cambio de CFI cruza la region central en GEOMETRY. */
static void metrics_pc(int i, int k)
{
    bool alt = alternate(i, is_secondary);
    int cfi = cfi_pc(i, is_secondary);
    int shift = is_secondary && displaced(i) ? 250 : 0;
    int segments = alt ? 2 : 1;
    int bits0 = alt ? (cfi == 2 ? 384 : 240) : 768;
    int a = i + shift;
    *quality_current = (struct quality_row){
        alt ? 22 : 5, 6, cfi, k, bits0, 864, 420+a, 530+a, 612+a, 731+a, 860+a, a-51, 0
    };
    assert(smooth_current->b == (i >= 8));
    *smooth_current = (struct smooth_row){
        i >= 8, i >= 8, 0, bits0, 864, 1420+a, 1530+a, 1860+a, 8*(6-segments), i < 8 ? 10 : 12
    };
    if ((fault == OVER_CAL && i == 4) || (fault == OVER_OBS && i == 21 && !is_secondary))
        quality_current->n0 = INT_MAX;
    bool identity = false;
    struct gain_row *g = gain_current();
    if (i < 8) {
        assert(!g && !twin_buffer(&identity) && !twin_inputs(k, si_used_rv, true));
        assert(gain_calibration(257 + 33 * i));
        return;
    }
    assert(g && g->flags == GAIN_PLAN && !gain_calibration(1));
    assert(!join_state.current && !join_state.k && !join_rows[i].mix && !join_rows[i].used);
    assert(late_current && epoch_current && late_current->flags == 1 + 4 * (
            (((i-8)/4) & 1) ^ (((i-8)/8) & 1) ^ (phase_mode-2)));
    int16_t *other = twin_buffer(&identity);
    assert(other && other == join_soft && identity && !twin_inputs(k, si_used_rv, false));
    assert(filled(other, sizeof twin_data()->circular, 0));
    memset(other, 0x61, 3U * (k+4) * sizeof *other);
    assert(twin_inputs(k, si_used_rv, true));
    assert(!twin_buffer(&identity) && !twin_inputs(k, si_used_rv, true));
    *g = (struct gain_row){
        GAIN_PLAN | GAIN_PRESENT | GAIN_APPLIED | GAIN_DEFINED, 10, 11+a, 12, 7+a, 4,
        5100+a, -5100+a, 0.25f*a, 0.5f*a, i*0.125f
    };
    *late_current = (struct late_row){
        1100+a, 2100+a, 3300+a, 6100+a, 4400+a, 2*segments, 5500+a,
        late_current->flags | 18, 24-2*segments, 4*(6-segments), 2*(6-segments)
    };
    *epoch_current = (struct epoch_counts){0, 24, 24};
    if (is_secondary && fault == IDENTITY) {
        if (i == 11) ++quality_current->angle;
        if (i == 12) ++smooth_current->d0;
        if (i == 13) ++late_current->t23b;
        if (i == 15) ++g->clip_w;
    }
    if (is_secondary && fault == DAMAGE) {
        switch (i) {
            case 13: quality_current->invalid = 1; break;
            case 14: bad_prefix = -1; break;
            case 18: quality_current->k += 8; break;
            case 21: quality_current->angle = -3143; break;
            case 22: --quality_current->n0; break;
            case 23: ++quality_current->n1; break;
            case 24: ++epoch_current->held11; break;
            case 25: --epoch_current->tail16; break;
            case 26: g->clip_w = 1632; break;
            case 27: g->initial = NAN; break;
            case 28: late_current->t11b = 10001; break;
            case 29: ++smooth_current->n1; break;
            case 30: ++epoch_current->updates11; break;
            case 31: smooth_current->err = 1; break;
            case 32: late_current->flags |= 8; break;
            case 33: g->flags ^= GAIN_APPLIED; break;
            case 34: --late_current->n4; break;
            case 35: ++late_current->n8; break;
            case 36: --late_current->n23; break;
            case 37: ++late_current->edge; break;
            case 38: ++smooth_current->interior; break;
            case 39: smooth_current->t01 = 10001; break;
            case 40: quality_current->rb = 47; break;
            case 41: twin_active->equal = false; break;
        }
    }
}

/* Aplicar la entrega de la imagen sobre una entrada controlada. El programa
 * turbo confirma la aritmetica de esa otra frontera por separado. */
static int esp_sdr_si_from_capture(const uint32_t *p, int n, int cp, int sf,
                                   uint8_t *out, size_t capacity)
{
    int i = position;
    inputs_pc(p, n, cp);
    assert(++si_calls == cfi_calls && !window_slot && sf == 5);
    assert(capacity == JOIN_BYTES && filled(out, capacity, 0));
    assert(quality_current && smooth_current && ((i < 8) == !late_current));
    assert(!!late_current == !!epoch_current && !twin_buffer(NULL));
    int g = has_grant(i, is_secondary) ? cfi_pc(i, is_secondary) : 0;
    si_used_cfi = g;
    si_used_rv = g ? join_rv(rows[i].phase) : -1;
    bad_prefix = bad_parse = denied = stopped = rc_turbo = 0;
    if (!is_secondary) {
        primary_expected_cfi = si_used_cfi;
        primary_expected_rv = si_used_rv;
        primary_grants += !!g;
    }
    if (!g) return 0;
    ++grants_pc;
    if ((fault == MASKS && !is_secondary && i == 13) ||
        (fault == DAMAGE && is_secondary && i == 19)) return -EINVAL;
    assert(twin_active && twin_active->payload == out && twin_active->iteration == UINT32_MAX);
    int k = fault == BYTES ? 1024 : 512;
    metrics_pc(i, k);
    int16_t llr[JOIN_VALUES + 16] = {0};
    if (i >= 8) memcpy(llr, join_soft, 3U*(k+4)*sizeof *llr);
    int kind = origin_pc(i, is_secondary);
    struct ctrl control = {.decoder = kind == SOLO_OWN ? &own : NULL};
    struct gap_block gap = {.accepted=(unsigned)iteration_pc(i, is_secondary)};
    if (is_secondary && fault == IDENTITY && i == 18) gap.accepted = 3;
    if (is_secondary && fault == DAMAGE && i == 20) {
        denied = 1;
        kind = SOLO_ARENA;
        control.decoder = NULL;
    }
    if (is_secondary && fault == DAMAGE && i == 17) rc_turbo = -EDOM;
    if (is_secondary && fault == DAMAGE && i == 42) stopped = 1;
    int crc = -1;
    allocs = 0;
    int result = primary_transfer(&control, &gap, llr, k, si_used_rv, out, &crc);
    assert(result == (denied ? -ENOMEM : rc_turbo) && allocs == (kind == SOLO_ARENA));
    assert(twin_active->iteration == ((result || stopped) ? UINT32_MAX : gap.accepted));
    if (is_secondary && fault == DAMAGE) {
        if (i == 15) out[k/8-4] ^= 1;
        if (i == 16) si_used_rv ^= 1;
        if (i == 43) return -EDOM;
        if (i == 44) return k/8-2;
    }
    if (is_secondary && fault == BYTES) {
        /* Alternar el byte afectado entre los cuatro ordenes, incluido el CRC. */
        if (i >= 8) {
            int change = ((i-8)/2 + 32*(phase_mode-2) + 64*join_inverse) % JOIN_BYTES;
            out[change] ^= 1;
        }
    }
    now += fault == LATE_SLOT && !is_secondary && i == 13 ? 125 * ms : ms;
    if (!is_secondary && !result) primary_crc += !!crc;
    return result ? result : crc ? k/8 - 3 : 0;
}

#pragma warning(push)
#pragma warning(disable : 5287)
#define printf write_line
#include "inspect.inc"
#undef printf
#pragma warning(pop)

/* El banco conserva el estado estatico de la aplicacion entre barridos.
 * Se inicializan solo los acumulados del dispositivo y de los dobles. */
static void reset_pc(void)
{
    assert(!scratch_live && !saved_active && !used_pc);
    memset(reuse_rows, 0, sizeof reuse_rows);
    memset(&span_stats, 0, sizeof span_stats);
    memset(&scratch_stats, 0, sizeof scratch_stats);
    memset(mask_bins, 0, sizeof mask_bins);
    memset(pair_bins, 0, sizeof pair_bins);
    memset(grant_bins, 0, sizeof grant_bins);
    memset(matched, 0, sizeof matched);
    memset(conflict, 0, sizeof conflict);
    errors_cfi = prefix_mismatch = dual_on = si_used_cfi = window_slot = 0;
    si_used_rv = -1;
    dual_submit = dual_join = dual_busy = dual_stack = fallback = 0;
    grants_pc = saved_pc = saves = restores = 0;
    turbo_calls = is_secondary = primary_grants = primary_crc = opens = closes = 0;
    initial_cfo = current_cfo = -127.5f;
}
#include "base_tests.inc"
#include "coast_test_sweep.inc"
