/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Public broadcast RX. Timing from NoModem 961c3ac cell_scan scan.c. */
#include <inttypes.h>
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
       pbch_slots = 24, branches = 4 };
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
#include "chip_clock.h"
#include "track_diag.h"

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
    int cap, frame, age_ms, peak_start;
    int stage[2], refs[2], pred[2];
    unsigned tried, crc, valid, confirmed, error;
    uint64_t elapsed;
};
static struct trace traces[pbch_slots];
static struct history {
    struct observation seen[pbch_slots];
    int count, confirmed;
} histories[branches];

/* Bound fixed internal RAM use to the expected ESP32 layout. */
_Static_assert(sizeof(histories) <= branches * (pbch_slots * 32 + 8), "Unexpected observation size");
_Static_assert(sizeof(traces) <= pbch_slots * 18 * 4, "Unexpected trace size");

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

/* Each weighting has its own timeline of accepted frame boundaries. */
struct references {
    uint64_t boundary;
    int frame, count;
    double periods[pbch_slots];
};
_Static_assert((int)pbch_slots <= (int)chip_capacity, "Projection capacity mismatch");

/* Convert the strict rounding boundaries for starts 0 through 640 into
 * decimated peak positions. Each phase has a different CIC delay offset.
 * Refine five positions per window and overlap only the final short tail. */
static int find_reference(const uint32_t *words, int pci, float residual, struct trace *r)
{
    struct pss_cand best = {0};
    const float *selected = NULL;
    int count = 0, delay = 0;
    for (int half = 0; half < 2; half++) {
        float *x = half ? g_x1 : g_x0;
        int phase = half * (CS_DEC / 2);
        int n = cs_decimate(words, burst_n, phase, x);
        int base = phase + CS_DEC - 1;
        double low = ((104000.0 - 0.5 / 0.064) / (us / 16) - base) / CS_DEC;
        double high = ((104000.0 + 640.5 / 0.064) / (us / 16) - base) / CS_DEC;
        int first = (int)floor(low) + 1;
        int last = (int)ceil(high) - 1;
        if (first < 0 || last + CS_PSS_LEN > n || last - first < 4) continue;
        for (int center = first + 2; ; center += 5) {
            if (center > last - 2) center = last - 2;
            struct pss_cand candidate = {.nid2 = pci % 3, .pos = center, .cfo_hz = residual};
            pss_refine(x, n, &candidate);
            if (candidate.metric >= CS_PSS_MIN && candidate.metric > best.metric &&
                isfinite(candidate.metric) && isfinite(candidate.cfo_hz) &&
                fabsf(candidate.cfo_hz) <= 50000) {
                best = candidate;
                selected = x;
                count = n;
                delay = base;
            }
            if (center == last - 2) break;
        }
    }
    /* Never reselect a peak after a secondary rejection. */
    if (!selected) {
        r->stage[0] = r->stage[1] = 1;
        return 0;
    }
    int raw = delay + CS_DEC * best.pos;
    r->peak_start = (int)lround((raw * (us / 16) - 104000) * 0.064);
    struct sss_hit hits[2];
    track_detect(selected, count, &best, hits);
    for (int i = 0; i < 2; i++) {
        const struct sss_hit *hit = &hits[i];
        if (!(hit->metric >= CS_SSS_MIN && hit->metric >= 1.8f * hit->second))
            r->stage[i] = 2;
        else if (3 * hit->nid1 + best.nid2 != pci || hit->layout != CS_FDD_NORMAL || hit->sf != 0)
            r->stage[i] = 3;
        else
            r->stage[i] = 4;
    }
    return raw;
}

/* Use the median of previous frame intervals even when this peak is absent. */
static int predict_start(struct references *refs, int frame, uint64_t t)
{
    if (refs->count < 2) return INT_MIN;
    double period = chip_median(refs->periods, refs->count - 1);
    return chip_project(refs->boundary, frame - refs->frame, period, t);
}

/* Retain the full cycle count without rounding the observed start to samples. */
static void record_boundary(struct references *refs, int frame, uint64_t boundary)
{
    if (refs->count) {
        int gap = frame - refs->frame;
        if (gap <= 0 || boundary <= refs->boundary) return;
        refs->periods[refs->count - 1] = (double)(boundary - refs->boundary) / gap;
    }
    refs->count++;
    refs->boundary = boundary;
    refs->frame = frame;
}

/* Test the two independent timelines on the CPU before initializing the radio. */
static bool clock_check(void)
{
    struct references refs[2] = {0};
    record_boundary(&refs[0], 1, frame_cycles);
    record_boundary(&refs[1], 1, frame_cycles);
    record_boundary(&refs[0], 3, 3 * frame_cycles);
    uint64_t t = 4 * frame_cycles - 20 * us;
    if (predict_start(&refs[0], 4, t) != 307 || predict_start(&refs[1], 4, t) != INT_MIN)
        return false;
    record_boundary(&refs[1], 3, 3 * frame_cycles + 500);
    return predict_start(&refs[1], 4, t) == 355 && predict_start(&refs[0], 4, t) == 307;
}

/* Branches zero and one require a current peak. Two and three only use prior
 * accepted boundaries. All four decode with the same residual frequency. */
static void diagnose(struct stats *s, struct trace *r, const uint32_t *words,
                     int k, float residual, uint64_t t, struct references refs[2], int pci)
{
    r->cap = 1;
    s->captures++;
    for (int i = 0; i < 2; i++) r->pred[i] = predict_start(&refs[i], r->frame, t);
    int raw = find_reference(words, pci, residual, r);
    int starts[branches] = {
        r->stage[0] == 4 ? r->peak_start : INT_MIN,
        r->stage[1] == 4 ? r->peak_start : INT_MIN,
        r->pred[0], r->pred[1]
    };
    for (int i = 0; i < branches; i++) {
        int branch = (i + k) % branches;
        if (starts[branch] < 0 || starts[branch] > 640) continue;
        decode_branch(s, r, words, branch, starts[branch], residual);
    }
    if (r->peak_start < 0 || r->peak_start > 640) return;
    uint64_t boundary = t + (uint64_t)raw * (us / 16) - 104000U;
    for (int i = 0; i < 2; i++)
        if (r->stage[i] == 4) record_boundary(&refs[i], r->frame, boundary);
}

/* Preserve frame indices even on missed captures and defer UART until the end. */
static void read_mib(struct stats *s, const struct group *g, long khz, float cfo)
{
    int32_t saved = esp_sdr_get_freq_corr_ppb();
    int32_t correction = lroundf(cfo * 1e6f / khz);
    float residual = g->sum - correction * 1e-6f * khz;
    int rc = esp_sdr_set_freq_corr_ppb(saved - correction);

    if (rc) failure(s, rc);
    else {
        sdr_sleep_ms(2);
        esp_sdr_dl_set_pci(g->pci);
    }
    /* Session local timing reference and minimum separation of scheduled frames. */
    enum { min_gap_frames = 11 };
    struct references refs[2] = {0};
    uint64_t first = 0;
    uint64_t earliest = 0;
    for (int k = 0; !rc && k < pbch_slots; k++) {
        uint64_t index, t;
        uint64_t at = projected_at(g->origin, frame_cycles, s->ppb, earliest, &index);
        earliest = index + min_gap_frames;
        struct trace *r = &traces[k];
        *r = (struct trace){
            .frame = (int)index, .age_ms = (int)((at - g->origin) / ms),
            .peak_start = INT_MIN, .elapsed = UINT64_MAX,
            .pred = {INT_MIN, INT_MIN}, .refs = {refs[0].count, refs[1].count}
        };
        s->scheduled++;
        if (!k) s->pbch_ms = r->age_ms;
        struct esp_sdr_rx_burst b;
        if (capture(s, at - 20 * us, false, &b, &t)) {
            if (!s->captures) first = t;
            if (t >= first) r->elapsed = t - first;
            diagnose(s, r, b.words, k, residual, t, refs, g->pci);
        }
    }
    discard(refs, sizeof(refs));
    discard(histories, sizeof(histories));
    esp_sdr_dl_set_cfo(0);
    esp_sdr_dl_set_pci(0);
    rc = esp_sdr_set_freq_corr_ppb(saved);
    if (rc) failure(s, rc);
    else sdr_sleep_ms(2);
}

/* Elapsed time is in CPU cycles from the first complete capture. */
static void report(const struct stats *s)
{
    for (int k = 0; k < s->scheduled; k++) {
        const struct trace *r = &traces[k];
        printf("TRACE k=%d cap=%d frame=%d age_ms=%d elapsed=%" PRIu64 " peak_start=%d "
               "raw_stage=%d norm_stage=%d raw_refs=%d norm_refs=%d raw_pred=%d norm_pred=%d "
               "try=%u crc=%u valid=%u confirmed=%u error=%u\n",
               k, r->cap, r->frame, r->age_ms, r->elapsed, r->peak_start,
               r->stage[0], r->stage[1], r->refs[0], r->refs[1], r->pred[0], r->pred[1],
               r->tried, r->crc, r->valid, r->confirmed, r->error);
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
    if (!clock_check()) {
        puts("ERR init=-1");
        fflush(stdout);
        vTaskDelete(NULL);
        return;
    }
    puts("CHECK ok=1");
    fflush(stdout);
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
