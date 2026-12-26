/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Banco C de transferencia de TWIN. No se incorpora a la aplicacion. */
#ifdef NDEBUG
#error Se requieren todas las comprobaciones
#endif
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <math.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
_Static_assert(sizeof(void *) * CHAR_BIT == HOST_BITS, "ABI inesperada");
enum { NORMAL, HOLES, EMPTY, SHORT_WRITE, REVERSE, DAMAGE, OVER_CAL, OVER_OBS,
       PARTIAL, MASKS, LATE_SLOT, RUNS };
static int fault, sent, ticks, reporting, shadow_calls, position, mismatch, reply, shadow_kind;
static int bad_prefix, bad_parse;
static uint64_t now, first_deadline, last_deadline;
static float storage[2][2048 + 16];
static float *g_x0 = storage[0] + 8, *g_x1 = storage[1] + 8;
static uint64_t sdr_cycles64(void) { return now; }
static uint32_t sdr_cycles32(void) { return (uint32_t)now; }

/* Reproducir el cierre corto de printf sin alterar los bytes del archivo. */
static int write_line(const char *format, ...)
{
    assert(reporting);
    va_list args;
    va_start(args, format);
    int n = vprintf(format, args);
    va_end(args);
    if (!strncmp(format, "T1 ", 3) && ++sent == 5 && fault == SHORT_WRITE) return n - 1;
    return n;
}
static void vTaskDelay(int n)
{
    assert(reporting && n == 1);
    ++ticks;
}
static uint32_t esp_rom_crc32_le(uint32_t crc, const uint8_t *p, size_t n)
{
    uint32_t acc = ~crc;
    while (n--) {
        acc ^= *p++;
        for (int j = 0; j < 8; ++j) acc = (acc >> 1) ^ ((acc & 1) ? 0xedb88320u : 0);
    }
    return ~acc;
}
static bool filled(const void *ptr, size_t n, uint8_t value)
{
    const uint8_t *p = ptr;
    while (n--) if (*p++ != value) return false;
    return true;
}

/* Dobles de las interfaces que dependen del dispositivo o de datos de celdas. */
enum { us = 240, ms = 1000 * us, frame_cycles = 10 * ms,
       burst_n = 1, cp_span = 1, ESP_SDR_RAR_CRC_BYTES = 3 };
struct sib1_info { int dummy; };
struct esp_sdr_rx_burst { const uint32_t *words; };
struct cfi_pair { int value, control; };
struct stats {
    int grants, regs, si_attempts, si_errors, si_crc, sib1, si_pairs, si_cap;
    int timing_ok, sync_error, sf5;
};
int si_used_cfi, si_used_rv, dual_on;
static int window_slot, matched[2], conflict[2], pair_bins[4][4], errors_cfi;
static int grant_bins[4], status_counts[5], prefix_mismatch;
static struct cfi_pair unscaled;
static int sib1_cell(const uint8_t *p, int len, struct sib1_info *s)
{
    assert(p && s && len > 0);
    return bad_prefix;
}
static int probe_parse(const uint8_t *p, int len)
{
    assert(p && len > 0);
    return bad_parse;
}
static void inspect_si(const uint8_t *p, int len)
{
    assert(p && len > 0);
    ++status_counts[bad_parse != 0];
}
void gap_parsed(int valid) { assert(valid == !bad_parse); }

/* Compilar el estado, JOIN, la comparacion y los dos emisores de la imagen. */
#pragma warning(push)
#pragma warning(disable : 5287)
#define printf write_line
#include "application.inc"
#undef printf
#pragma warning(pop)

struct quality_row *quality_current;
struct smooth_row *smooth_current;
struct late_row *late_current;
struct epoch_counts *epoch_current;
static struct phase_row rows[PHASE_CAPACITY];
static void guards(void)
{
    for (int r = 0; r < 2; ++r) {
        assert(filled(storage[r], 8 * sizeof(float), 0xa5));
        assert(filled(storage[r] + 2056, 8 * sizeof(float), 0xa5));
    }
    assert(filled((uint8_t *)g_x1 + QUALITY_BYTES, 8192 - QUALITY_BYTES, 0xa5));
}

/* La primera decision usa el mismo fragmento de reserva y entrega que TWIN.
 * El segundo programa del banco comprueba el turbo real con sus reservas. */
typedef struct { enum solo_origin kind; } srsran_tdec_t;
static srsran_tdec_t own = {SOLO_OWN}, temporary = {SOLO_ARENA};
struct pusch_workspace { uint8_t *data; };
struct ctrl { srsran_tdec_t *decoder; struct pusch_workspace turbo_workspace; };
static int denied, allocs, stopped, rc_turbo;
static void *pusch_arena_alloc(size_t size)
{
    assert(size == sizeof temporary);
    ++allocs;
    return denied ? NULL : &temporary;
}
static struct pusch_workspace pusch_arena_exchange(struct pusch_workspace work) { return work; }
static int pdsch_turbo(struct gap_block *gap, srsran_tdec_t *dec, int16_t *demi,
                       int k, uint8_t *out, int *crc)
{
    assert(dec && demi && out && crc && gap && gap->turbo);
    assert(twin_active && twin_active->origin == dec->kind);
    assert(filled(demi + 3 * (k + 4), 16 * sizeof *demi, 0));
    memset(out, 0x36, k / 8);
    *crc = gap->accepted != 0;
    gap->stopped = stopped != 0;
    return rc_turbo;
}
static int primary_transfer(struct ctrl *control, struct gap_block *gap, int16_t *demi,
                            int K, int rv, uint8_t *out, int *crc_ok)
{
    const int subframe = 5;
    const bool borrowed = false;
    struct pusch_workspace saved;
#include "handoff.inc"
    return result;
}

/* Vigilar que la segunda pasada ocurra fuera de la inspeccion y de JOIN. */
int solo_decode(int16_t *llr, int k, uint8_t *out, size_t capacity,
                enum solo_origin primary, enum solo_origin *shadow)
{
    assert(llr == join_soft && k > 24 && k <= JOIN_BITS && capacity == JOIN_BYTES);
    assert(!quality_current && !smooth_current && !late_current && !epoch_current);
    assert(!twin_active && !join_state.current && !join_state.k);
    assert(!join_rows[position].mix && !join_rows[position].used);
    assert(phase_rows[position].grant && !phase_rows[position].veto && join_rows[position].trust);
    assert(primary == SOLO_OWN || primary == SOLO_ARENA);
    assert(filled(llr, 3U * (k + 4) * sizeof *llr, 0x61));
    assert(filled(out, capacity, 0));
    ++shadow_calls;
    now += ms;
    *shadow = (enum solo_origin)shadow_kind;
    memset(out, 0x36, k / 8);
    if (mismatch >= 0) out[mismatch] ^= 1;
    return reply;
}

/* Tomar el instante de la rejilla sin generar una sola muestra de radio. */
static bool capture(struct stats *s, uint64_t at, bool probe, struct esp_sdr_rx_burst *b,
                    uint64_t *t)
{
    position = phase_count - 1;
    assert(!probe && !reporting && !ticks && position == s->si_pairs - 1);
    assert(at > now && (!position || at > last_deadline));
    if (!position) first_deadline = at;
    last_deadline = at;
    if (position >= 8) {
        assert(!join_state.current && !join_state.k && !join_rows[position].mix);
        assert(filled(twin_data()->circular, sizeof twin_data()->circular, 0));
    }
    b->words = NULL;
    *t = at;
    now = at + ms;
    guards();
    return true;
}
void scratch_open(void) { assert(!join_soft); }
void scratch_close(void) { assert(!twin_active && !join_state.current && !join_state.k); }
static float esp_sdr_dl_get_cfo(void) { return 0; }
static void esp_sdr_dl_set_cfo(float x) { assert(isfinite(x)); }
static int esp_sdr_dl_refine_cp_status(const uint32_t *p, int n, int nominal,
                                        int span, bool option, bool *locked)
{
    assert(!p && n == burst_n && span == cp_span && !option);
    *locked = true;
    return nominal;
}
static int esp_sdr_cfi4(const uint32_t *p, int n, int cp, struct cfi_pair *vote)
{
    assert(!p && n == burst_n && cp > 0 && window_slot == position + 1);
    vote->value = unscaled.value = 1;
    return fault == MASKS && position == 13 ? -1 : 0;
}

/* Solo se ejercita el plan de una consulta SI con control negativo SF6. */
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
void span_masks(const uint32_t *p, int n, int cp, float cfo, unsigned *fallbacks,
                unsigned *a, unsigned *b)
{
    assert(!p && n == burst_n && cp > 0 && isfinite(cfo) && fallbacks && !twin_active);
    *a = si_used_cfi ? 1 : 0;
    *b = 0;
    if (fault == MASKS) {
        if (position == 10) *a = 2;
        if (position == 11) *b = 1;
        if (position == 12) *a = 8;
    }
}

/* El bloque de prueba tiene seis PRB fuera de la zona central y CFI uno.
 * Los estados de CRC se inyectan con una pauta ajena al plan de ponderacion. */
static int esp_sdr_si_from_capture(const uint32_t *p, int count, int cp, int sf,
                                   uint8_t *out, size_t capacity)
{
    int i = position;
    assert(!p && count == burst_n && cp > 0 && sf == 5 && capacity == JOIN_BYTES);
    assert(quality_current && smooth_current && filled(out, capacity, 0));
    assert((i < 8) == !late_current && !!late_current == !!epoch_current);
    assert(!twin_buffer(NULL) && join_rows[i].mix == (i < 8));
    si_used_cfi = 0;
    si_used_rv = -1;
    bad_prefix = bad_parse = 0;
    mismatch = -1;
    if (fault == EMPTY || (fault == HOLES && i % 11 < 2)) return 0;
    si_used_cfi = 1;
    si_used_rv = join_rv(rows[i].phase);
    if (fault == MASKS && i == 13) {
        bool identity;
        assert(!twin_active && !twin_buffer(&identity));
        return -EINVAL;
    }
    assert(twin_active && twin_active->payload == out && twin_active->iteration == UINT32_MAX);
    unsigned a = i % 9;
    bool same = i >= 8 && (((i - 8) % 12) < 2 || i % 13 == 0);
    reply = same ? (int)a : (i % 5 ? (2 * i + 1) % 9 : 0);
    shadow_kind = i < 51 ? SOLO_ARENA : SOLO_OWN;
    *quality_current = (struct quality_row){
        5, 6, 1, 512, 768, 864, 420+i, 530+i, 612+i, 731+i, 860+i, i-51, 0
    };
    if ((fault == OVER_CAL && i == 4) || (fault == OVER_OBS && i == 21))
        quality_current->n0 = INT_MAX;
    if (fault == MASKS) {
        if (i == 14) quality_current->invalid = 1;
        bad_prefix = i == 15;
        bad_parse = i == 16;
    }
    smooth_current->n0 = 768;
    smooth_current->n1 = 864;
    smooth_current->zero = 10;
    struct gain_row *g = gain_current();
    bool identity = false;
    if (i < 8) {
        assert(!g && !twin_buffer(&identity) && !twin_inputs(512, si_used_rv, true));
        assert(gain_calibration(257 + 33 * i));
    } else {
        assert(g == &anchor_run->gains[i - 8] && !gain_calibration(1));
        assert(g->flags == gain_plan(i, join_inverse) && late_current == twin_late(i));
        assert(epoch_current == &anchor_run->epoch[i] && !join_state.k);
        int16_t *other = twin_buffer(&identity);
        assert(other == join_soft && identity == (((i - 8) % 12) < 2));
        if (identity) assert(!twin_inputs(512, si_used_rv, false));
        memset(other, 0x61, sizeof twin_data()->circular);
        assert(twin_inputs(512, si_used_rv, same));
        assert(!twin_buffer(&identity) && !twin_inputs(512, si_used_rv, same));
        g->flags |= 2 | (g->flags ? 4 : 0) | (i % 3 ? 16 : 0) | (i % 2 ? 480 : 0);
        g->zero_u = 10;
        g->clip_u = 11 + i;
        g->zero_w = 12;
        g->clip_w = 7 + i;
        g->added = 4;
        g->concentration = 5100 + i;
        g->projection = -5100 + i;
        g->initial = 0.25f * i;
        g->final = 0.5f * i;
        g->ratio = i % 3 ? i * 0.125f : 0;
        smooth_current->zero = g->flags & GAIN_APPLIED ? g->zero_w : g->zero_u;
        smooth_current->applied = 1;
        late_current->t11b = 6100;
        late_current->flags |= 18;
        epoch_current->held11 = 24;
        epoch_current->tail16 = 24;
    }
    int16_t llr[3 * (512 + 4) + 16] = {0};
    if (same) memset(llr, 0x61, 3 * (512 + 4) * sizeof *llr);
    struct ctrl control = {.decoder = shadow_kind == SOLO_OWN ? &own : NULL};
    struct gap_block gap = {.accepted = a};
    int crc = -1;
    allocs = 0;
    rc_turbo = fault == MASKS && i == 17 ? -EDOM : 0;
    int result = primary_transfer(&control, &gap, llr, 512, si_used_rv, out, &crc);
    assert(result == rc_turbo && allocs == (shadow_kind == SOLO_ARENA));
    assert(twin_active->iteration == (rc_turbo ? UINT32_MAX : a));
    assert(twin_active->paired == (i >= 8) && twin_active->equal == same);
    now += fault == LATE_SLOT && i == 13 ? 125 * ms : ms;
    return result ? result : crc ? 512 / 8 - 3 : 0;
}

#pragma warning(push)
#pragma warning(disable : 5287)
#include "inspect.inc"
#pragma warning(pop)

/* Las dos ABI deben compartir incluso las posiciones extremas de cada zona. */
static void prepare(int mode)
{
    memset(storage, 0xa5, sizeof storage);
    memset(rows, 0, sizeof rows);
    memset(join_rows, 0, sizeof join_rows);
    memset(&join_state, 0, sizeof join_state);
    memset(status_counts, 0, sizeof status_counts);
    memset(wipes, 0, sizeof wipes);
    phase_rows = rows;
    phase_count = 0;
    phase_mode = mode;
    plan = 2;
    first_deadline = last_deadline = 0;
    now = (UINT64_C(1) << 34) - 900 * ms;
    grid_skips = grid_links = grid_bad = valid_dt = 0;
    two_step = one_step = later = ready40 = 0;
    elapsed_dt = work_cycles = wait_ticks = 0;
    ticks = sent = reporting = shadow_calls = allocs = 0;
    denied = stopped = rc_turbo = bad_prefix = bad_parse = 0;
    mismatch = -1;
    assert(!twin_late(-1) && !twin_late(7) && !twin_late(104));
    assert(!twin_read_late(-1) && !twin_read_late(104));
    for (int j = 0; j < 8; ++j) assert(filled(twin_read_late(j), sizeof(struct late_row), 0));
    guards();
}

/* Probar la transferencia de las dos clases de reserva y las sumas saturadas
 * sobre cada tamano del turbo. El llamante nunca debe prestar JOIN en PH8. */
static void handoff(void)
{
    unsigned cases = 0, values = 0;
    for (int mode = 2; mode <= 3; ++mode)
        for (int kind = 1; kind <= 2; ++kind)
            for (int k = 40; k <= 1024; k += k < 512 ? 8 : 16) {
                prepare(mode);
                join_soft = twin_data()->circular;
                int16_t llr[JOIN_VALUES + 16] = {0};
                const int n = 3 * (k + 4);
                int16_t palette[] = {-32768, -32767, -7, -1, 0, 1, 5, 32766, 32767};
                for (int h = 0; h < 2; ++h) {
                    struct twin_primary p = {.iteration = UINT32_MAX};
                    struct ctrl c = {.decoder = kind == SOLO_OWN ? &own : NULL};
                    struct gap_block gap = {.accepted = (unsigned)((k / 8 + h) % 9)};
                    int phase = 2 * (mode - 2) + 4 * h;
                    int rv = join_rv(phase), crc = -1;
                    phase_count = h + 1;
                    rows[h].phase = (int8_t)phase;
                    join_rows[h].mix = 1;
                    join_state.current = &join_rows[h];
                    join_state.second = h != 0;
                    for (int t = 0; t < n; ++t) llr[t] = palette[(h ? t / 9 : t) % 9];
                    twin_active = &p;
                    allocs = 0;
                    assert(!primary_transfer(&c, &gap, llr, k, rv, p.payload, &crc));
                    assert(allocs == (kind == SOLO_ARENA) && crc == (gap.accepted > 0));
                    assert(p.iteration == gap.accepted && p.origin == kind && p.k == k && p.rv == rv);
                    assert(!sib_pair_llr(llr, k, rv, p.origin));
                    assert(join_state.k == k && join_rows[h].used == h);
                    twin_active = NULL;
                    for (int t = 0; t < n; ++t) {
                        int value = palette[t % 9];
                        assert(join_soft[t] == value);
                        if (h) value += palette[(t / 9) % 9];
                        if (value < -32768) value = -32768;
                        if (value > 32767) value = 32767;
                        assert(llr[t] == value);
                    }
                }
                join_reset();
                assert(filled(join_soft, n * sizeof *join_soft, 0));
                join_soft = NULL;
                ++cases;
                values += n;
            }
    assert(cases == 4 * 92);
    fprintf(stderr, "PASS JOIN casos=%u componentes=%u\n", cases, values);
}

/* Usar respuestas controladas para distinguir validacion, agotamiento y veto.
 * El segundo vector siempre es temporal y no puede sobrevivir a twin_finish. */
static struct twin_primary synthetic;
static struct gain_row *direct(int i, int a, int b, bool same, int origin)
{
    prepare(2);
    position = i;
    phase_count = i + 1;
    anchor_run = (struct anchor_sweep *)(void *)g_x1;
    quality_rows = anchor_run->rows;
    memset(anchor_run, 0, sizeof *anchor_run);
    memset(twin_data(), 0, sizeof *twin_data());
    late_rows = twin_data()->late;
    join_soft = twin_data()->circular;
    memset(join_soft, 0x61, sizeof twin_data()->circular);
    si_used_cfi = 2;
    rows[i] = (struct phase_row){.ok=1, .work=1, .grant=1, .step=6, .dt=1,
                                 .phase=0, .rv=0, .crc=a!=0, .uper=a!=0};
    join_rows[i] = (struct join_result){.trust=1, .accepted=a!=0};
    quality_rows[i] = (struct quality_saved){.rb=1, .nr=2, .cfi=2, .k=JOIN_BITS};
    synthetic = (struct twin_primary){
        .k=JOIN_BITS, .len=a ? JOIN_BYTES-3 : 0, .iteration=a, .prefix=a!=0,
        .paired=true, .equal=same, .origin=(enum solo_origin)origin
    };
    memset(synthetic.payload, 0x36, sizeof synthetic.payload);
    struct gain_row *r = &anchor_run->gains[i - 8];
    r->flags = gain_plan(i, join_inverse) ? 7 : 2;
    reply = b;
    shadow_kind = origin;
    return r;
}

static void finish(struct gain_row *r, bool valid, int calls, bool err)
{
    struct phase_row ph = rows[position];
    struct join_result j = join_rows[position];
    struct twin_primary p = synthetic;
    twin_finish(position, valid, &synthetic);
    assert(!memcmp(&ph, &rows[position], sizeof ph) && !memcmp(&j, &join_rows[position], sizeof j));
    assert(!memcmp(&p, &synthetic, sizeof p) && shadow_calls == calls);
    assert(!!(r->flags & GAIN_ERROR) == err && wipes[JOIN_BYTES] == (unsigned)calls);
    assert(filled(join_soft, sizeof twin_data()->circular, 0));
    guards();
}

static void decisions(void)
{
    unsigned cases = 0, mutations = 0, vetoes = 0;
    for (int kind = 1; kind <= 2; ++kind) {
        for (int a = 0; a <= 8; ++a)
            for (int b = 0; b <= 8; ++b)
                for (int when = 0; when < 3; ++when) {
                    int i = when == 2 ? 8 : 10;
                    bool same = when > 0;
                    struct gain_row *r = direct(i, a, b, same, kind);
                    bool compare = same || (a && b);
                    if (!compare) mismatch = JOIN_BYTES - 1;
                    finish(r, true, 1, same && a != b);
                    assert(!!(r->flags & TWIN_COMPARE) == compare);
                    assert(!!(r->flags & TWIN_SAME) == compare);
                    assert(!!(r->flags & TWIN_IDENTITY) == (when == 2));
                    assert(!!(r->flags & TWIN_ARENA) == (kind == SOLO_ARENA));
                    assert(twin_data()->state[i-8] == ((a ? a : 9) | ((b ? b : 9) << 4)));
                    ++cases;
                }
        for (int byte = 0; byte < JOIN_BYTES; ++byte)
            for (int type = 0; type < 4; ++type) {
                int accepted = type >= 2 ? 8 : 0;
                struct gain_row *r = direct(type == 0 || type == 2 ? 8 : 10,
                                            accepted, accepted, type != 3, kind);
                mismatch = byte;
                finish(r, true, 1, true);
                assert((r->flags & TWIN_COMPARE) && !(r->flags & TWIN_SAME));
                ++mutations;
            }
        for (int bad = 0; bad < 28; ++bad) {
            struct gain_row *r = direct(8, 3, 3, true, kind);
            switch (bad) {
                case 0: break;
                case 1: synthetic.iteration = UINT32_MAX; break;
                case 2: synthetic.origin = SOLO_UNKNOWN; break;
                case 3: synthetic.prefix = false; break;
                case 4: synthetic.paired = false; break;
                case 5: synthetic.equal = false; break;
                case 6: synthetic.len++; break;
                case 7: synthetic.k = INT_MAX; break;
                case 8: synthetic.rv = 1; break;
                case 9: join_rows[8].mix = 1; break;
                case 10: join_rows[8].used = 1; break;
                case 11: join_rows[8].trust = 0; break;
                case 12: rows[8].veto = 1; break;
                case 13: rows[8].phase = 2; break;
                case 14: rows[8].uper = 0; break;
                case 15: si_used_cfi = 1; break;
                case 16: quality_rows[8].invalid = 1; break;
                case 17: quality_rows[8].k = 512; break;
                case 18: anchor_run->smooth[8].err = 1; break;
                case 19: twin_late(8)->flags |= 8; break;
                case 20: join_state.k = 40; break;
                case 21: r->flags ^= GAIN_APPLIED; break;
                case 22: bad_prefix = -1; break;
                case 23: bad_parse = -1; break;
                case 24: shadow_kind = 3 - kind; break;
                case 25: shadow_kind = SOLO_UNKNOWN; break;
                case 26: reply = 9; break;
                case 27: reply = -SOLO_RESTORE; break;
            }
            finish(r, bad != 0, bad >= 22, true);
            if (bad >= 24) assert(twin_data()->state[0] == 0xa3);
            ++vetoes;
        }
    }
    for (int failure = 0; failure < 3; ++failure) {
        struct gain_row *r = direct(8, 1, 1, true, SOLO_ARENA);
        int16_t llr[JOIN_VALUES + 16] = {0};
        int crc = 0;
        struct ctrl control = {0};
        struct gap_block gap = {.accepted = 1};
        synthetic.origin = SOLO_UNKNOWN;
        synthetic.iteration = UINT32_MAX;
        twin_active = &synthetic;
        denied = failure == 0;
        stopped = failure == 1;
        rc_turbo = failure == 2 ? -EINVAL : 0;
        int rc = primary_transfer(&control, &gap, llr, JOIN_BITS, 0, synthetic.payload, &crc);
        assert(rc == (denied ? -ENOMEM : rc_turbo) && synthetic.iteration == UINT32_MAX);
        assert(allocs == 1 && synthetic.origin == (denied ? SOLO_UNKNOWN : SOLO_ARENA));
        twin_active = NULL;
        finish(r, true, 0, true);
        ++vetoes;
    }
    join_soft = NULL;
    anchor_run = NULL;
    late_rows = NULL;
    quality_rows = NULL;
    fprintf(stderr, "PASS estados=%u mutaciones=%u vetos=%u\n", cases, mutations, vetoes);
}

/* Una corrupcion por fila con recalculo real de CRC y enlace al emitir. */
static void damage(void)
{
    struct gain_row *g = anchor_run->gains;
    struct twin_storage *d = twin_data();
    g[0].flags ^= GAIN_PLAN;
    g[1].flags ^= TWIN_PREFIX;
    g[2].flags ^= TWIN_PREFIX2;
    g[3].flags ^= TWIN_UPER2;
    g[4].flags ^= TWIN_SAME;
    g[5].flags ^= TWIN_COMPARE;
    g[6].flags ^= TWIN_IDENTITY;
    d->state[7] = 0;
    d->state[8] |= 0xf0;
    d->state[9] |= 0x0f;
    g[10].initial = NAN;
    g[11].ratio = -1;
    d->equal[1] ^= 1U << 4;
    g[13].projection = 6102;
    g[14].concentration = 10001;
    g[15].final = 0;
    g[16].clip_w = 1247;
    g[17].added = 13;
    d->calibration[2] = 10;
    anchor_run->clips[4] = 1632;
}

/* Un solo retraso fuerza una oportunidad posterior. Se exige que el instante
 * siguiente conserve el origen y que el cierre no pueda publicarse como bueno. */
static void sweeps(void)
{
    for (int mode = 2; mode <= 3; ++mode)
        for (join_inverse = 0; join_inverse <= 1; ++join_inverse)
            for (fault = 0; fault < RUNS; ++fault) {
                prepare(mode);
                struct stats s = {.regs=1};
                directed = join_inverse != 0;
                read_cfi(&s, now, join_inverse ? 955 : 0, 0, frame_cycles);
                assert(!twin_active && !join_soft && !quality_current && !smooth_current);
                assert(!late_current && !epoch_current && !ticks && !reporting);
                assert(phase_count == 104 && s.si_attempts == 104 && s.si_cap == 104);
                assert(valid_dt == 103 && grid_links == 103 && !grid_bad && grid_skips == 487);
                assert(!one_step && two_step == 7U + (fault == LATE_SLOT));
                assert(later == 96U - (fault == LATE_SLOT));
                assert(elapsed_dt == UINT64_C(2832000000) && elapsed_dt == last_deadline-first_deadline);
                assert(turn == 1 + join_inverse);
                assert(wipes[sizeof(struct twin_primary)] == 104 && wipes[JOIN_BYTES] == (unsigned)shadow_calls);
                assert(filled(twin_data()->circular, sizeof twin_data()->circular, 0));
                int expected_calls = 0;
                for (int i = 0; i < 104; ++i) {
                    int step = !i ? 0 : i < 8 ? 2 : 6;
                    if (fault == LATE_SLOT && (i == 14 || i == 15)) step += i == 14 ? 4 : -4;
                    assert(rows[i].step == step && rows[i].dt == (int64_t)step * 20 * ms);
                    assert(rows[i].phase == 2 * (mode - 2) + 4 * (i % 2));
                    assert(rows[i].rv == (rows[i].grant ? join_rv(rows[i].phase) : -1));
                    assert(join_rows[i].mix == (i < 8));
                    assert(join_rows[i].used == (i == 1 && rows[0].grant && rows[1].grant));
                    if (i >= 8 && rows[i].grant && !(fault == MASKS && i >= 10 && i <= 17) &&
                        !(fault == OVER_OBS && i == 21)) ++expected_calls;
                }
                assert(shadow_calls == expected_calls);
                if (fault == PARTIAL) --phase_count;
                if (fault == REVERSE) anchor_run->gains[95].flags |= TWIN_ARENA;
                if (fault == DAMAGE) damage();
                assert(!twin_emit(48, 0) && !twin_emit(0, 2));
                uint8_t packet[Y1_BYTES];
                assert(!y1_pack(packet, -1, 0) && !y1_pack(packet, 104, 0) && !y1_pack(packet, 0, 2));
                printf("RUN %d %d %d\n", mode, join_inverse, fault);
                reporting = 1;
                int length = phase_count;
                span_report();
                reporting = 0;
                assert(ticks == 2 * length + (fault == PARTIAL ? 0 : 96));
                assert(!anchor_run && !quality_rows && !late_rows && !phase_count);
                assert(filled(g_x0, 8192, 0) && filled(g_x1, QUALITY_BYTES, 0));
                assert(filled(rows, sizeof rows, 0) && filled(join_rows, sizeof join_rows, 0));
                guards();
            }
}

int main(void)
{
    handoff();
    decisions();
    sweeps();
    puts("PASS transferencia TWIN");
    return 0;
}
