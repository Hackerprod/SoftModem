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
       pbch_slots = 24, branches = 9 };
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
#include "cross_diag.h"

/* Deferred counters only. Keep the original trace layout unchanged. */
static struct sss_row secondary[pbch_slots];
_Static_assert(sizeof(secondary) <= 160 * pbch_slots, "Unexpected secondary trace size");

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
    int cap, frame, age_ms, nominal, cp, lock, base_mhz, shift0;
    int pss_start, pss_mhz, predicted, held, refs, cal_n, cal_used, cal_mhz, stage;
    unsigned tried, crc, valid, confirmed, error;
    int peak_start, peak_pred;
    uint64_t elapsed;
};
static struct trace traces[pbch_slots];
static struct history {
    struct observation seen[pbch_slots];
    int count, confirmed;
} histories[branches];

/* The probe histories retain their own capture times and peak positions.
 * Only the final two branches use these extra confirmation checks. */
static struct probe_history {
    uint64_t time[pbch_slots];
    int raw[pbch_slots];
} probe_history[2];

/* Bound fixed internal RAM use to the expected ESP32 layout. */
_Static_assert(sizeof(histories) <= branches * (24 * 32 + 8), "Unexpected observation size");
_Static_assert(sizeof(traces) <= 24 * 26 * 4, "Unexpected trace size");

/* Preserve missing values instead of reporting a false zero residual. */
static int scaled(float value, int scale)
{
    double v = (double)value * scale;
    return isfinite(v) && v > INT_MIN && v <= INT_MAX ? (int)lround(v) : INT_MIN;
}

/* Each successful bit requires a compatible earlier observation in this branch. */
static void decode_branch(struct stats *s, struct trace *r, const uint32_t *words,
                          int branch, int start, float cfo, uint64_t t, int raw)
{
    unsigned bit = 1U << branch;
    struct history *h = &histories[branch];
    struct probe_history *probe = branch >= 7 ? &probe_history[branch - 7] : NULL;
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
                if (probe && chip_predict(probe->time[i], probe->raw[i], h->seen[i].mib.sfn,
                                          t, raw) != current.mib.sfn) continue;
                r->confirmed |= bit;
                if (!h->confirmed) s->confirmed++;
                h->confirmed = 1;
                break;
            }
            if (probe) {
                probe->time[h->count] = t;
                probe->raw[h->count] = raw;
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

/* One sweep owns all timing and calibration data. The current capture
 * cannot contribute to its own prediction or residual estimate. */
struct chip_point {
    uint64_t time;
    int raw;
    struct observation decoded;
};
/* This independent time series never contributes to acquisition or calibration. */
struct peak_clock {
    uint64_t boundary;
    int frame, count;
    double periods[pbch_slots];
};
struct references {
    struct peak_clock peaks;
    uint64_t first, boundary;
    int frame, delta, count, n;
    double periods[pbch_slots];
    struct chip_point oldest, newest;
    float hz[pbch_slots];
};
_Static_assert((int)pbch_slots == (int)chip_capacity, "Calibration capacity mismatch");

/* Project from hardware cycles without rounding intermediate milliseconds. */
static int projected_shift(uint64_t t, uint64_t origin)
{
    if (t <= origin) return INT_MIN;
    const double samples_per_second = 23.8636;
    double samples = samples_per_second * (t - origin) / (us * 1000000.0);
    return samples <= INT_MAX ? (int)lround(samples) : INT_MIN;
}

/* Convert the strict rounding boundaries for starts 0 through 640 into
 * decimated peak positions. Each phase has a different CIC delay offset.
 * Refine five positions per window and overlap only the final short tail. */
static int find_reference(const uint32_t *words, int pci, float residual, int *raw, float *hz,
                          int64_t offset, struct sss_row *row)
{
    struct pss_cand best = {0};
    float top = 0;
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
            /* Log subthreshold eligible scores without changing selection. */
            if (candidate.metric > top && isfinite(candidate.metric) &&
                isfinite(candidate.cfo_hz) && fabsf(candidate.cfo_hz) <= 50000)
                top = candidate.metric;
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
    /* A failed full SSS decision never falls back to another peak. */
    row->ps = scaled(top, 1000000);
    if (!selected) return 1;
    *raw = delay + CS_DEC * best.pos;
    struct sss_hit hit;
    sss_detect(selected, count, &best, &hit);
    /* Invert the scheduled sample clock before rounding, on the winning phase. */
    int nominal_pos = (int)lround(((104000.0 + (double)offset) / (us / 16) - delay) / CS_DEC);
    /* Signed refined minus base offset in millihertz. */
    row->dcfo = scaled(best.cfo_hz - residual, 1000);
    sss_compare(selected, count, &best, pci / 3, nominal_pos, residual, &hit, row);
    if (!(hit.metric >= CS_SSS_MIN && hit.metric >= 1.8f * hit.second)) return 2;
    if (3 * hit.nid1 + best.nid2 != pci || hit.layout != CS_FDD_NORMAL || hit.sf != 0) return 3;

    *hz = best.cfo_hz;
    return 4;
}
/* A calibration point must agree on both the scheduled and physical clocks. */
static bool agrees(const struct chip_point *a, const struct chip_point *b)
{
    return coherent(&a->decoded, &b->decoded) &&
        chip_predict(a->time, a->raw, a->decoded.mib.sfn, b->time, b->raw) == b->decoded.mib.sfn;
}

/* Only branch three has an independently measured current PSS and MIB. */
static void calibrate(struct references *refs, uint64_t t, int raw, float hz)
{
    const struct history *h = &histories[3];
    struct chip_point point = {t, raw, h->seen[h->count - 1]};
    if (fabsf(hz) > 20000 || refs->n >= pbch_slots) return;
    if (refs->n && (!agrees(&refs->oldest, &point) || !agrees(&refs->newest, &point))) return;
    if (!refs->n) refs->oldest = point;
    refs->newest = point;
    refs->hz[refs->n++] = hz;
}

/* Record a measured frame boundary only after all branches have decoded. */
static void diagnose(struct stats *s, struct trace *r, const uint32_t *words,
                     int k, int64_t offset, float residual, uint64_t t, struct references *refs,
                     int pci, int khz)
{
    r->cap = 1;
    if (s->captures) r->shift0 = projected_shift(t, refs->first);
    else refs->first = t;
    s->captures++;
    if (t >= refs->first) r->elapsed = t - refs->first;
    r->nominal = (int)lround((double)offset * 0.064);
    if (r->nominal >= 0 && r->nominal <= 640) {
        bool locked = false;
        esp_sdr_dl_set_cfo(residual);
        r->cp = esp_sdr_dl_refine_cp_status(words, burst_n, r->nominal, 224, false, &locked);
        r->lock = locked;
        esp_sdr_dl_set_cfo(0);
    }
    if (refs->count) r->held = r->nominal + refs->delta;
    if (refs->count >= 2) {
        double period = chip_median(refs->periods, refs->count - 1);
        r->predicted = chip_project(refs->boundary, r->frame - refs->frame, period, t);
    }
    float calibrated;
    bool ready = chip_estimate(refs->hz, refs->n, khz, &calibrated, &r->cal_used);
    if (ready) r->cal_mhz = scaled(calibrated, 1000);
    int raw = 0;
    float hz = NAN;
    r->stage = find_reference(words, pci, residual, &raw, &hz, offset, &secondary[k]);
    struct peak_clock *peaks = &refs->peaks;
    if (peaks->count >= 2) {
        double period = chip_median(peaks->periods, peaks->count - 1);
        r->peak_pred = chip_project(peaks->boundary, r->frame - peaks->frame, period, t);
    }
    if (r->stage >= 2) r->peak_start = (int)lround((raw * (us / 16) - 104000) * 0.064);
    if (r->stage == 4) {
        r->pss_start = r->peak_start;
        r->pss_mhz = scaled(hz, 1000);
    }
    int starts[branches] = {r->cp, r->nominal,
        r->shift0 == INT_MIN ? INT_MIN : r->nominal - r->shift0,
        r->pss_start, r->predicted, ready ? r->predicted : INT_MIN, r->held, r->peak_start, r->peak_pred};
    for (int i = 0; i < branches; i++) {
        int branch = (i + k) % branches;
        if (starts[branch] < 0 || starts[branch] > 640) continue;
        /* Invert the sample grid only for the projected probe. Branch seven
         * keeps the actual measured peak even when the full SSS test fails. */
        int peak = branch == 8 ? (int)lround((104000.0 + starts[branch] / 0.064) / (us / 16)) : raw;
        decode_branch(s, r, words, branch, starts[branch], branch == 5 ? calibrated : residual, t, peak);
    }
    if (r->peak_start >= 0 && r->peak_start <= 640) {
        uint64_t edge = t + (uint64_t)raw * (us / 16) - 104000U;
        int gap = r->frame - peaks->frame;
        if (!peaks->count || (gap > 0 && edge > peaks->boundary)) {
            if (peaks->count)
                peaks->periods[peaks->count - 1] = (double)(edge - peaks->boundary) / gap;
            peaks->count++;
            peaks->boundary = edge;
            peaks->frame = r->frame;
        }
    }
    if (r->pss_start < 0 || r->pss_start > 640) return;
    uint64_t boundary = t + (uint64_t)raw * (us / 16) - 104000U;
    if (!refs->count) refs->delta = r->pss_start - r->nominal;
    else {
        int gap = r->frame - refs->frame;
        if (gap <= 0 || boundary <= refs->boundary) return;
        refs->periods[refs->count - 1] = (double)(boundary - refs->boundary) / gap;
    }
    refs->count++;
    refs->boundary = boundary;
    refs->frame = r->frame;
    if (r->valid & (1U << 3)) calibrate(refs, t, raw, hz);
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
    memset(secondary, 0, sizeof(secondary));
    struct references refs = {0};
    uint64_t earliest = 0;
    for (int k = 0; !rc && k < pbch_slots; k++) {
        uint64_t index, t;
        uint64_t at = projected_at(g->origin, frame_cycles, s->ppb, earliest, &index);
        earliest = index + min_gap_frames;
        struct trace *r = &traces[k];
        *r = (struct trace){
            .frame = (int)index, .age_ms = (int)((at - g->origin) / ms),
            .nominal = INT_MIN, .cp = INT_MIN, .base_mhz = scaled(residual, 1000),
            .shift0 = INT_MIN, .pss_start = INT_MIN, .pss_mhz = INT_MIN, .elapsed = UINT64_MAX,
            .predicted = INT_MIN, .held = INT_MIN, .refs = refs.count, .cal_n = refs.n,
            .cal_mhz = INT_MIN, .peak_start = INT_MIN, .peak_pred = INT_MIN
        };
        s->scheduled++;
        if (!k) s->pbch_ms = r->age_ms;
        struct esp_sdr_rx_burst b;
        if (capture(s, at - 20 * us, false, &b, &t))
            diagnose(s, r, b.words, k, (int64_t)at - (int64_t)t, residual, t, &refs, g->pci, (int)khz);
    }
    discard(&refs, sizeof(refs));
    discard(histories, sizeof(histories));
    discard(probe_history, sizeof(probe_history));
    esp_sdr_dl_set_cfo(0);
    esp_sdr_dl_set_pci(0);
    rc = esp_sdr_set_freq_corr_ppb(saved);
    if (rc) failure(s, rc);
    else sdr_sleep_ms(2);
}

/* Frequency values are millihertz and elapsed time is in CPU cycles. */
static void report(const struct stats *s)
{
    for (int k = 0; k < s->scheduled; k++) {
        const struct trace *r = &traces[k];
        printf("TRACE k=%d cap=%d frame=%d age_ms=%d nominal=%d cp=%d lock=%d base_mhz=%d "
               "shift0=%d pss_start=%d pss_mhz=%d predicted=%d held=%d refs=%d cal_n=%d "
               "cal_used=%d cal_mhz=%d elapsed=%" PRIu64 " stage=%d peak_start=%d peak_pred=%d try=%u crc=%u valid=%u confirmed=%u error=%u",
               k, r->cap, r->frame, r->age_ms, r->nominal, r->cp, r->lock, r->base_mhz,
               r->shift0, r->pss_start, r->pss_mhz, r->predicted, r->held, r->refs, r->cal_n,
               r->cal_used, r->cal_mhz, r->elapsed, r->stage, r->peak_start, r->peak_pred, r->tried, r->crc, r->valid, r->confirmed, r->error);
        const struct sss_row *d = &secondary[k];
        printf(" ps=%d eq=%d dt=%d dcfo=%d", d->ps, d->eq, d->dt, d->dcfo);
        for (int i = 0; i < cross_count; i++) {
            const struct sss_summary *a = &d->arm[i];
            int p = CROSS_LABELS[i];
            printf(" %c_max=%d %c_sec=%d %c_exp=%d %c_rank=%d %c_flags=%d %c_mask=%d %c_rival=%d",
                   p, a->max, p, a->sec, p, a->exp, p, a->rank, p, a->flags, p, a->mask, p, a->rival);
        }
        putchar('\n');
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


/* CPU only. The drift case retains eighteen inliers so the endpoint veto
 * must reject it. The last pair requires correction for the displaced peak. */
static bool clock_check(void)
{
    float hz[chip_capacity], estimate;
    int used;
    for (int i = 0; i < chip_capacity; i++) hz[i] = i % 2 ? 102.0f : 98.0f;
    if (chip_estimate(hz, 17, 2000000, &estimate, &used)) return false;
    if (!chip_estimate(hz, 18, 2000000, &estimate, &used) || used != 18 || estimate != 100) return false;
    if (!chip_estimate(hz, 24, 2000000, &estimate, &used) || used != 24 || estimate != 100) return false;
    for (int i = 18; i < chip_capacity; i++) hz[i] += 500;
    if (chip_estimate(hz, 24, 2000000, &estimate, &used) || used != 18) return false;
    uint64_t tick = UINT64_C(4294967200);
    uint64_t late = tick + frame_cycles + 20 * us;
    return chip_predict(tick, 7400, 1023, tick + frame_cycles, 7400) == 0 &&
           chip_predict(tick, 7400, 100, late, 7400) == -1 &&
           chip_predict(tick, 7400, 100, late, 7080) == 101;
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
