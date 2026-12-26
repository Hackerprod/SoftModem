/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Public broadcast RX. Timing from NoModem 961c3ac cell_scan scan.c. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "sdr_os.h"
#include "esp_heap_caps.h"
#include "scan.h"
#include "lte_phy_internal.h"
#include <errno.h>
#include "confirmation.h"
#include "match_pool.h"
#include <esp_sdr/esp_sdr.h>
#include <esp_sdr/esp_sdr_rx.h>

#if defined(CONFIG_ESP_PHY_CALIBRATION_AND_DATA_STORAGE) || !CONFIG_LTE_PHY_ANY_CELL
#error Receiver requires volatile calibration and runtime PCI
#endif
#if CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ != 240 || CONFIG_ESP_CONSOLE_UART_BAUDRATE != 115200 || !CONFIG_ESP_CONSOLE_UART_DEFAULT
#error Receiver timing requires 240 MHz and UART0 at 115200
#endif

extern int32_t esp_sdr_fofs_khz;
enum { burst_n = ESP_SDR_SAMPLES_MAX,
       us = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ, ms = 1000 * us, frame_cycles = 10 * ms,
       pbch_slots = 24, branches = 7 };
static float *g_x0, *g_x1;
/* Report byte addressable free memory and the largest contiguous block. */
struct heap_snapshot {
    unsigned free_bytes, largest;
};
static struct heap_snapshot before_arena, after_arena, after_init;

static struct heap_snapshot heap_snapshot_now(void)
{
    multi_heap_info_t info;
    heap_caps_get_info(&info, MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
    return (struct heap_snapshot){info.total_free_bytes, info.largest_free_block};
}

#include <limits.h>
#include "cp_meter.h"

struct stats {
    int bursts, errors, pss, probes, passes;
    int strong, hypothesis, direct, candidates, anchor, consensus, alloc_error, ppb;
    unsigned age_ms, probe2_ms, pbch_ms;
    int scheduled, captures, attempts, crc, valid, confirmed, decode_errors;
    struct group selected;
};
#include "anchor.h"
#include "consensus.h"

/* One worker owns both arms and clears the shared sweep after each command. */
static struct match_pool pool;
static struct {
    float metric;
    struct group candidate;
} weak_best;
static struct stats arms[2];
enum { initial_ppb = -9100 };
_Static_assert(max_rounds * phases == ANCHOR_CAPACITY, "Sweep size mismatch");

static void failure(struct stats *s, int rc)
{
    if (rc) s->errors++;
}

/* Schedule a complete capture. Never process a partial bank or a stale timestamp. */
static bool capture(struct stats *s, uint64_t at, bool probe, struct esp_sdr_rx_burst *b, uint64_t *t)
{
    int64_t lead = ((int64_t)at - (int64_t)sdr_cycles64()) / us;
    if (lead > 1800) sdr_sleep_us(lead - 1200);
    int rc = sdr_cycles64() >= at ? -ETIME :
        esp_sdr_rx_capture_at(probe ? ESP_SDR_RATE_40MSPS : ESP_SDR_RATE_16MSPS,
                              burst_n, b, at, 5000, t);
    if (!rc && b->count == burst_n) return true;
    failure(s, rc ? rc : -EIO);
    return false;
}

/* Advance on the original sample clock so delayed processing skips whole periods. */
static uint64_t next_at(uint64_t origin, unsigned period)
{
    uint64_t limit = sdr_cycles64() + 2 * ms;
    if (origin >= limit) return origin;
    return origin + ((limit - origin + period - 1) / period) * period;
}

/* Apply the clock slope to elapsed cycles only. Keep the integer grid
 * index for SFN checks independently of the rounded hardware deadline. */
static uint64_t projected_at(uint64_t origin, unsigned nominal, int ppb, uint64_t earliest, uint64_t *index)
{
    uint64_t limit = sdr_cycles64() + 2 * ms;
    double period = nominal * (1.0 + ppb * 1e-9);
    uint64_t steps = limit > origin ? (uint64_t)ceil((limit - origin) / period) : 0;
    /* Stay on the corrected grid and skip expired deadlines in whole frames. */
    if (steps < earliest) steps = earliest;
    if (index) *index = steps;
    return origin + (uint64_t)llround(steps * period);
}

/* From mcrx01 pair.inc. Freeze the first normalized SF0 decision.
 * Count all SF5 candidates on the same sweep even after a direct decision. */
static void normalized(const struct pss_hit *h, int n, int m, uint64_t t)
{
    struct stats *s = &arms[1];
    struct sss_global_diag gd;
    sss_global_detect(g_x0, n, g_x1, m, h, &gd);
    struct cs_ident id = gd.selected[1];
    if (id.sss.layout != CS_FDD_NORMAL || !(id.sss.metric > 0) ||
        !isfinite(id.pss.cfo_hz) || fabsf(id.pss.cfo_hz) > 50000) return;
    int raw = (id.half ? CS_DEC / 2 : 0) + CS_DEC * id.pss.pos + CS_DEC - 1;
    if (id.sss.sf == 5) {
        s->strong++;
        anchors[s->candidates++] = (anchor_t){t_boundary(t, raw), id.pss.cfo_hz, id.pci};
    } else if (gd.accepted[1] && id.sss.sf == 0) {
        s->strong++;
        if (s->direct) return;
        s->direct = 1;
        s->selected = (struct group){.pci = id.pci, .sum = id.pss.cfo_hz, .count = 1,
                                     .origin = t + (uint64_t)raw * (us / 16) - 104000U};
    }
}

/* Only a complete error free sweep can enter the pair and consensus paths. */
static void select_normalized(struct stats *s)
{
    s->ppb = initial_ppb;
    if (s->direct || s->errors || s->bursts != ANCHOR_CAPACITY) return;
    s->anchor = anchor_choose(&s->selected, s->candidates, s->ppb);
    if (s->anchor) return;
    int fitted = 0;
    int fit = consensus_seed(s->candidates, &fitted);
    if (fit < 0) {
        s->alloc_error++;
        failure(s, fit);
    } else if (fit && anchor_choose(&s->selected, s->candidates, fitted)) {
        s->anchor = s->consensus = 1;
        s->ppb = fitted;
    }
}

/* Select one admissible root per capture before updating the frame anchor. */
static void observe(const uint32_t *words, uint64_t t, struct stats *s)
{
    struct pss_hit h;
    int n = cs_decimate(words, burst_n, 0, g_x0);
    pss_search(g_x0, n, CS_SHIFTS_WIDE, &h);
    float peak = h.cand[h.best][0].metric;
    s->bursts++;
    if (peak < CS_PSS_MIN) return;
    s->pss++;
    int m = cs_decimate(words, burst_n, CS_DEC / 2, g_x1);
    normalized(&h, n, m, t);
    struct burst_pick pick = {0};
    for (int r = 0; r < 3; r++) {
        struct cs_ident id = {0};
        if (h.cand[r][0].metric < CS_PSS_MIN) continue;
        int ok = cs_identify(g_x0, n, g_x1, m, h.cand[r], &id);
        consider_root(&pick, ok, &id);
    }
    if (!pick.sure) return;
    const struct cs_ident *best = &pick.id;
    /* CIC delay and half sample phase followed by the normal CP symbol offset. */
    int raw = (best->half ? CS_DEC / 2 : 0) + CS_DEC * best->pss.pos + CS_DEC - 1;
    uint64_t origin = t + (uint64_t)raw * (us / 16) - 104000U - best->sss.sf * ms;
    /* Strict comparison retains the first equal score. Origin already includes
     * the subframe adjustment. Never average distinct weak observations. */
    if (pick.sure == 1 && best->sss.layout == CS_FDD_NORMAL &&
        (best->sss.sf == 0 || best->sss.sf == 5) && best->sss.metric > weak_best.metric) {
        weak_best.metric = best->sss.metric;
        weak_best.candidate = (struct group){.pci = best->pci, .count = 1,
                                            .sum = best->pss.cfo_hz, .origin = origin};
    }
    record_pick(&pool, &pick, origin);
}

/* A second sampling rate moves images away. Report the result independently of PBCH. */
static void real_cell(struct stats *s, const struct group *g, float cfo)
{
    for (int k = 0; k < 2; k++) {
        uint64_t at = projected_at(g->origin + 104000U - 150 * us, 5 * ms, s->ppb, 0, NULL), t;
        struct esp_sdr_rx_burst b;
        /* Scheduled ages include missed opportunities. Counts report actual captures. */
        unsigned age = (unsigned)((at - g->origin) / ms);
        if (k == 0) s->age_ms = age;
        else s->probe2_ms = age;
        if (!capture(s, at, true, &b, &t)) continue;
        s->probes++;
        int n = cs_decimate_by(b.words, burst_n, 40, 0, g_x0);
        float peak = cs_pss_peak(g_x0, n, g->pci % 3, cfo);
        if (peak >= 0.25f) s->passes++;
    }
}

/* Erase temporary public broadcast decisions after each sweep. */
static void discard(void *data, size_t size)
{
    volatile unsigned char *p = data;
    while (size--) *p++ = 0;
}

/* Only diagnostics leave RAM. One history per branch prevents cross confirmation. */
struct trace {
    int cap, frame, age_ms, nominal, cp, lock, base_mhz, cp_mhz, quality, cp_ok;
    int shift, shift0;
    int lo_before, lo_after, seed_delta, sync_rc, sf0, coherence, sync_mhz, delta;
    unsigned tried, crc, valid, confirmed, error;
};
static struct trace traces[pbch_slots];
static struct history {
    struct observation seen[pbch_slots];
    int count, confirmed;
} histories[branches];

/* Bound fixed internal RAM use to the expected ESP32 layout. */
_Static_assert(sizeof(histories) <= 7 * (24 * 32 + 8), "Unexpected observation size");
_Static_assert(sizeof(traces) <= 24 * 25 * 4, "Unexpected trace size");

/* Preserve missing values instead of reporting a false zero residual. */
static int scaled(float value, int scale)
{
    double v = (double)value * scale;
    return isfinite(v) && v > INT_MIN && v <= INT_MAX ? (int)lround(v) : INT_MIN;
}

/* Each successful bit requires a compatible earlier observation in this branch. */
static void decode_branch(struct stats *s, struct trace *r, const uint32_t *words,
                          int branch, int start, float cfo)
{
    unsigned bit = 1U << branch;
    struct history *h = &histories[branch];
    struct observation current = {.frame = r->frame};
    esp_sdr_dl_set_cfo(cfo);
    r->tried |= bit;
    s->attempts++;
    int result = esp_sdr_mib_decode(words, burst_n, start, &current.mib);
    esp_sdr_dl_set_cfo(0);
    if (result == 1) {
        r->crc |= bit;
        s->crc++;
        if (usable(&current.mib)) {
            r->valid |= bit;
            s->valid++;
            for (int i = 0; i < h->count; i++) {
                if (!coherent(&h->seen[i], &current)) continue;
                r->confirmed |= bit;
                if (!h->confirmed) s->confirmed++;
                h->confirmed = 1;
                break;
            }
            h->seen[h->count++] = current;
        } else result = -EINVAL;
    }
    if (result < 0) {
        r->error |= bit;
        s->decode_errors++;
    }
    discard(&current, sizeof(current));
}

/* Only the current session retains actual capture timestamps. */
struct references {
    uint64_t first, locked;
    int delta;
};

/* Project from hardware cycles without rounding intermediate milliseconds. */
static int projected_shift(uint64_t t, uint64_t origin)
{
    if (t <= origin) return INT_MIN;
    const double samples_per_second = 23.8636;
    double samples = samples_per_second * (t - origin) / (us * 1000000.0);
    return samples <= INT_MAX ? (int)lround(samples) : INT_MIN;
}

/* The two signs always share a denominator. Invalid rows keep both disabled. */
static void assign_pair(int *starts, int center, int distance)
{
    if (distance < 0 || distance > center || distance > 640 - center) return;
    starts[0] = center - distance;
    starts[1] = center + distance;
}

/* The independent CRS diagnostic never gates decoding or supplies its CFO. */
static void diagnose(struct stats *s, struct trace *r, const uint32_t *words,
                     int k, int64_t offset, float residual, uint64_t t, struct references *refs)
{
    r->cap = 1;
    /* The first complete capture starts the nominal reference even without lock. */
    if (s->captures) r->shift0 = projected_shift(t, refs->first);
    else refs->first = t;
    if (r->seed_delta != INT_MIN) r->shift = projected_shift(t, refs->locked);
    s->captures++;
    r->nominal = (int)lround((double)offset * 0.064);
    bool nominal_ok = r->nominal >= 0 && r->nominal <= 640;
    bool cp_in_range = false;
    cp_estimate meter = {.hz = NAN, .quality = NAN};
    if (nominal_ok) {
        bool locked = false;
        esp_sdr_dl_set_cfo(residual);
        r->cp = esp_sdr_dl_refine_cp_status(words, burst_n, r->nominal, 224, false, &locked);
        r->lock = locked;
        cp_in_range = r->cp >= 0 && r->cp <= 640;
        if (cp_in_range) {
            meter = measure_cp(words, burst_n, r->cp);
            r->cp_mhz = scaled(meter.hz, 1000);
            r->quality = scaled(meter.quality, 10000);
            r->cp_ok = meter.ok && isfinite(meter.hz) && isfinite(meter.quality);
        }
    }
    int start = -1, sf = -1;
    float coherence = NAN;
    esp_sdr_dl_set_cfo(0);
    r->sync_rc = esp_sdr_dl_sync(words, burst_n, &start, &sf, &coherence, NULL);
    r->coherence = scaled(coherence, 10000);
    if (!r->sync_rc) {
        r->sf0 = sf == 0;
        r->sync_mhz = scaled(esp_sdr_dl_get_cfo(), 1000);
        if (cp_in_range && start >= 0) r->delta = start - r->cp;
    }
    esp_sdr_dl_set_cfo(0);
    /* Freeze a lock before decoding. Only prior captures can seed this row. */
    if (!nominal_ok) return;
    if (r->seed_delta == INT_MIN && cp_in_range && r->lock && r->cp != r->nominal) {
        refs->delta = r->cp - r->nominal;
        refs->locked = t;
    }
    int starts[branches] = {cp_in_range ? r->cp : -1, r->nominal, -1, -1, -1, -1, -1};
    if (r->seed_delta != INT_MIN) {
        int center = r->nominal + r->seed_delta;
        if (center >= 0 && center <= 640) {
            starts[2] = center;
            assign_pair(starts + 3, center, r->shift);
        }
    }
    assign_pair(starts + 5, r->nominal, r->shift0);
    for (int i = 0; i < branches; i++) {
        int branch = (i + k) % branches;
        if (starts[branch] < 0) continue;
        decode_branch(s, r, words, branch, starts[branch], residual);
    }
}

/* Preserve frame indices even on missed captures and defer UART until the end. */
static void read_mib(struct stats *s, const struct group *g, long khz, float cfo)
{
    int32_t saved = esp_sdr_get_freq_corr_ppb();
    int32_t correction = lroundf(cfo * 1e6f / khz);
    float residual = g->sum - correction * 1e-6f * khz;
    /* Read the LO residual in Hz before and after the same correction. */
    int lo_before = esp_sdr_get_lo_residual_hz();
    int rc = esp_sdr_set_freq_corr_ppb(saved - correction);
    int lo_after = esp_sdr_get_lo_residual_hz();
    if (rc) failure(s, rc);
    else {
        sdr_sleep_ms(2);
        esp_sdr_dl_set_pci(g->pci);
    }
    /* Session local timing reference and minimum separation of scheduled frames. */
    enum { min_gap_frames = 11 };
    struct references refs = {.delta = INT_MIN};
    uint64_t earliest = 0;
    for (int k = 0; !rc && k < pbch_slots; k++) {
        uint64_t index, t;
        uint64_t at = projected_at(g->origin, frame_cycles, s->ppb, earliest, &index);
        earliest = index + min_gap_frames;
        struct trace *r = &traces[k];
        *r = (struct trace){
            .lo_before = lo_before, .lo_after = lo_after,
            .shift = INT_MIN, .shift0 = INT_MIN,
            .seed_delta = refs.delta, .frame = (int)index, .age_ms = (int)((at - g->origin) / ms),
            .nominal = INT_MIN, .cp = INT_MIN, .base_mhz = scaled(residual, 1000),
            .cp_mhz = INT_MIN, .quality = INT_MIN, .sync_rc = INT_MIN,
            .coherence = INT_MIN, .sync_mhz = INT_MIN, .delta = INT_MIN
        };
        s->scheduled++;
        if (!k) s->pbch_ms = r->age_ms;
        struct esp_sdr_rx_burst b;
        if (capture(s, at - 20 * us, false, &b, &t))
            diagnose(s, r, b.words, k, (int64_t)at - (int64_t)t, residual, t, &refs);
    }
    discard(histories, sizeof(histories));
    esp_sdr_dl_set_cfo(0);
    esp_sdr_dl_set_pci(0);
    rc = esp_sdr_set_freq_corr_ppb(saved);
    if (rc) failure(s, rc);
    else sdr_sleep_ms(2);
}

/* LO readings are in Hz. CFO readings are in millihertz and quality metrics are scaled by ten thousand. */
static void report(const struct stats *s)
{
    for (int k = 0; k < s->scheduled; k++) {
        const struct trace *r = &traces[k];
        printf("TRACE k=%d cap=%d frame=%d age_ms=%d nominal=%d cp=%d lock=%d "
               "lo_before=%d lo_after=%d base_mhz=%d cp_mhz=%d quality=%d cp_ok=%d sync_rc=%d sf0=%d "
               "coherence=%d sync_mhz=%d delta=%d seed_delta=%d shift=%d shift0=%d try=%u crc=%u valid=%u confirmed=%u error=%u\n",
               k, r->cap, r->frame, r->age_ms, r->nominal, r->cp, r->lock,
               r->lo_before, r->lo_after, r->base_mhz, r->cp_mhz, r->quality, r->cp_ok, r->sync_rc, r->sf0,
               r->coherence, r->sync_mhz, r->delta, r->seed_delta, r->shift, r->shift0, r->tried, r->crc, r->valid,
               r->confirmed, r->error);
    }
    printf("MIB scheduled=%d bursts=%d pss=%d sss=%d weak=%d matches=%d hypothesis=%d probes40=%d hits40=%d "
           "direct=%d candidates=%d anchor=%d consensus=%d age_ms=%u probe2_ms=%u "
           "pbch_ms=%u alloc_error=%d pbch_slots=%d pbch_captures=%d attempts=%d "
           "crc=%d valid=%d confirmed=%d decode_errors=%d errors=%d stack_min=%u "
           "heap_init=%u largest_init=%u\n",
           ANCHOR_CAPACITY, s->bursts, s->pss, s->strong, pool.weak, s->selected.count, s->hypothesis, s->probes,
           s->passes, s->direct, s->candidates, s->anchor, s->consensus, s->age_ms,
           s->probe2_ms, s->pbch_ms, s->alloc_error, s->scheduled, s->captures,
           s->attempts, s->crc, s->valid, s->confirmed, s->decode_errors, s->errors,
           (unsigned)uxTaskGetStackHighWaterMark(NULL), after_init.free_bytes, after_init.largest);
}
/* Immediate normalized selection with full SF5 fallback when needed. */
static void receive(long khz)
{
    long mhz = (khz + 500) / 1000;
    esp_sdr_fofs_khz = khz - mhz * 1000;
    int rc = esp_sdr_set_freq_corr_ppb(0);
    if (!rc) rc = esp_sdr_set_freq(mhz);
    if (rc) failure(&arms[0], rc);
    else {
        sdr_sleep_ms(2);
        uint64_t base = sdr_cycles64();
        for (int k = 0; k < ANCHOR_CAPACITY; k++) {
            uint64_t phase = (k % phases) * 17ULL * ms / 20 + ((k / phases) & 1) * 17ULL * ms / 40;
            uint64_t at = next_at(base + phase, frame_cycles), t;
            struct esp_sdr_rx_burst b;
            if (capture(&arms[0], at, false, &b, &t)) observe(b.words, t, &arms[0]);
            if (arms[1].direct) break;
        }
    }
    struct stats *s = &arms[1];
    s->bursts = arms[0].bursts;
    s->pss = arms[0].pss;
    s->errors = arms[0].errors;
    select_normalized(s);
    /* Test a weak hypothesis only after a complete error free sweep.
     * Leave the normalized selection and its acquisition counters untouched. */
    const struct group *g = &s->selected;
    if (!g->count && !s->direct && !s->anchor && !pool.strong &&
        !s->errors && s->bursts == ANCHOR_CAPACITY && weak_best.candidate.count) {
        g = &weak_best.candidate;
        s->hypothesis = 1;
    }
    if (g->count) {
        if (esp_sdr_get_freq_corr_ppb() != 0) failure(s, -EIO);
        else {
            float cfo = g->sum / g->count;
            real_cell(s, g, cfo);
            read_mib(s, g, khz, cfo);
        }
    }
    report(s);
    discard(arms, sizeof(arms));
    discard(anchors, sizeof(anchors));
    discard(&pool, sizeof(pool));
    discard(&weak_best, sizeof(weak_best));
    discard(g_x0, 4096 * sizeof(float));
}

/* Require an explicit tune and bounded count on each command. */
static void command(char *line)
{
    char *tail;
    if (strncmp(line, "mib ", 4)) { puts("ERR command"); return; }
    long khz = strtol(line + 4, &tail, 10);
    if (*tail != ' ' || khz < 1840000 || khz > 2780000) { puts("ERR frequency"); return; }
    long rounds = strtol(tail, &tail, 10);
    if (rounds != max_rounds) { puts("ERR rounds"); return; }
    if (strcmp(tail, " BI")) { puts("ERR order"); return; }
    receive(khz);
}


/* Pin timing and capture to one CPU. Discard malformed lines in full. */
static void receiver(void *arg)
{
    /* Reserve the PHY workspace before SDR allocations fragment the heap. */
    before_arena = heap_snapshot_now();
    int rc = pusch_arena_init();
    after_arena = heap_snapshot_now();
    if (!rc) rc = esp_sdr_set_freq_corr_ppb(0);
    if (!rc) rc = esp_sdr_init();
    if (!rc) rc = esp_sdr_rx_set_lpf(0);
    if (!rc) rc = esp_sdr_rx_set_gain(40);
    if (!rc) g_x0 = malloc(4096 * sizeof(float));
    if (!rc && (!g_x0 || pss_init())) rc = -ENOMEM;
    if (!rc) rc = sdr_phy_worker_start_on(0);
    if (rc) {
        printf("ERR init=%d\n", rc);
        fflush(stdout);
        vTaskDelete(NULL);
        return;
    }
    g_x1 = g_x0 + 2048;
    after_init = heap_snapshot_now();
    puts("READY");
    fflush(stdout);
    char line[48], c;
    size_t n = 0;
    bool invalid = false;
    for (;;) {
        if (read(STDIN_FILENO, &c, 1) != 1) { sdr_sleep_ms(5); continue; }
        if (c == '\n' || c == '\r') {
            line[n] = 0;
            if (invalid) puts("ERR input");
            else if (n) command(line);
            invalid = false;
            n = 0;
            fflush(stdout);
        } else if (c < ' ' || c > '~' || n == sizeof(line)-1) invalid = true;
        else line[n++] = c;
    }
}

void app_main(void)
{
    sdr_os_init();
    if (xTaskCreatePinnedToCore(receiver, "receiver", 16384, NULL, 5, NULL, 1) != pdPASS)
        puts("ERR task");
}
