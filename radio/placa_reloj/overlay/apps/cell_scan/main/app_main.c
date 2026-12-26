/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Public synchronization PBCH and PCFICH only. Observations live for one request. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "sdr_os.h"
#include "cell_search.h"
#include "confirmation.h"
#include <esp_sdr/esp_sdr.h>
#include <esp_sdr/esp_sdr_rx.h>

#if defined(CONFIG_ESP_PHY_CALIBRATION_AND_DATA_STORAGE) || !CONFIG_LTE_PHY_ANY_CELL
#error Receiver requires volatile calibration and runtime PCI
#endif
#if CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ != 240 || CONFIG_ESP_CONSOLE_UART_BAUDRATE != 115200 || !CONFIG_ESP_CONSOLE_UART_DEFAULT
#error Receiver timing requires 240 MHz and UART0 at 115200
#endif

extern int32_t esp_sdr_fofs_khz;
extern int reloj_crs_fino(const uint32_t *words, int n, int fst, int sf, float *new_coh, float *delta_hz);
enum { burst_n = ESP_SDR_SAMPLES_MAX, phases = 6, max_rounds = 16,
       us = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ, ms = 1000 * us, frame_cycles = 10 * ms,
       attempts = 6 };
static float *g_x0, *g_x1;
struct group {
    int pci, count;
    float sum;
    uint64_t origin;
    int anchor_count;
};
struct anchor { int pci; uint64_t origin; };
static struct anchor anchor_pool[phases * max_rounds];
static int anchor_used;
struct pss_path {
    int strong, identified, same, sf5, locked, aligned, nominal, residual, compatible;
    int synced, histogram[4], controls;
    float global_peak, root_peak, peak, secondary, delta_max, score, margin, control_score;
};
struct stats {
    struct pss_path path;
    int bursts, errors, last_error, pss, sss, used, best;
    int probes, passes, tries, crc, valid, confirmed, nprb, ports, precise;
    float peak, secondary, probe_peak;
    int captures, synced, histogram[4], controls;
    float score, margin, control_score;
    int timing_ok, sync_error, sf5, coh_ok, cp_ok, nominal_ok, cfo_ok;
    float coh_sum, coh_max;
    int ab_pairs, ab_excluded, crs_fine_pairs;
    int ab_error_a[attempts], ab_error_b[attempts];
    float fine_before_each[attempts], fine_after_each[attempts], fine_delta_each[attempts];
    double ab_err_a, ab_err_b, fine_coh_before, fine_coh_after, fine_delta;
    float drift_ppm, drift_uncertainty;
    int drift_anchors;
    int drift_excl_short, drift_excl_spread, drift_excl_holdout, drift_excl_uncertainty;
    uint64_t drift_age;
    struct group groups[phases * max_rounds];
};
struct diag_counts { int locked, aligned, strong, identified; };
static struct diag_counts diag_a, diag_b;
static void pss_cfi(struct stats *s, const uint32_t *words, int pci, int nominal, int cp,
                    bool locked, bool solo_diagnostico);

__attribute__((noinline)) static void pss_pair_diagnostic(const uint32_t *words, int pci,
        int nominal_a, int nominal_b, int cp_a, int cp_b, bool locked_a, bool locked_b,
        struct diag_counts *out_a, struct diag_counts *out_b)
{
    struct stats temporary = {0};
    pss_cfi(&temporary, words, pci, nominal_a, cp_a, locked_a, true);
    out_a->locked += temporary.path.locked;
    out_a->aligned += temporary.path.aligned;
    out_a->strong += temporary.path.strong;
    out_a->identified += temporary.path.identified;
    memset(&temporary.path, 0, sizeof(temporary.path));
    pss_cfi(&temporary, words, pci, nominal_b, cp_b, locked_b, true);
    out_b->locked += temporary.path.locked;
    out_b->aligned += temporary.path.aligned;
    out_b->strong += temporary.path.strong;
    out_b->identified += temporary.path.identified;
}

/* Fit clock drift from independent frame anchors, accounting for skipped frames. */
static bool clock_fit(const struct group *g, float *ppm, float *uncertainty, int *used, int *reason)
{
    double slopes[128];
    int indexes[phases * max_rounds], independent = 0, count = 0;
    for (int i = 0; i < anchor_used; i++)
        if (anchor_pool[i].pci == g->pci) indexes[independent++] = i;
    *used = independent;
    *reason = 0;
    if (independent < 3) { *reason = 1; return false; }
    /* Hold out the last anchor and estimate only from earlier observations. */
    int hold = indexes[independent - 1], prior_n = independent - 1;
    for (int x = 0; x + 1 < prior_n; x++) {
        uint64_t a = anchor_pool[indexes[x]].origin, b = anchor_pool[indexes[x + 1]].origin;
        if (b <= a) continue;
        uint64_t d = b - a;
        long periods = lround((double)d / frame_cycles);
        if (periods < 2 || count >= 128) continue;
        double slope = ((double)d - (double)periods * frame_cycles) / ((double)periods * frame_cycles) * 1e6;
        if (fabs(slope) < 5000.0) slopes[count++] = slope;
    }
    if (!count) { *reason = 1; return false; }
    for (int i = 0; i < count; i++) for (int j = i + 1; j < count; j++)
        if (slopes[j] < slopes[i]) { double v = slopes[i]; slopes[i] = slopes[j]; slopes[j] = v; }
    double med = slopes[count / 2], spread = 0;
    for (int i = 0; i < count; i++) spread = fmax(spread, fabs(slopes[i] - med));
    *ppm = (float)med; *uncertainty = (float)spread;
    if (spread >= 1000.0) { *reason = 2; return false; }
    uint64_t last_prior = anchor_pool[indexes[prior_n - 1]].origin;
    uint64_t held = anchor_pool[hold].origin;
    if (held <= last_prior) { *reason = 3; return false; }
    uint64_t elapsed = held - last_prior;
    long elapsed_frames = lround((double)elapsed / frame_cycles);
    if (elapsed_frames < 1) { *reason = 3; return false; }
    double nominal_elapsed = (double)elapsed_frames * frame_cycles;
    double predicted = (double)last_prior + nominal_elapsed * (1.0 + med / 1e6);
    /* Reject holdout timing error beyond 40 decoder samples. */
    if (fabs((double)held - predicted) * 0.064 > 40.0) { *reason = 3; return false; }
    if (spread * nominal_elapsed / 1e6 * 0.064 > 40.0) { *reason = 4; return false; }
    return true;
}

static void failure(struct stats *s, int rc)
{
    s->errors++;
    s->last_error = rc;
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

/* Count one strong normal FDD match per capture. Track the latest frame anchor. */
static void observe(const uint32_t *words, uint64_t t, struct stats *s)
{
    struct pss_hit h;
    int n = cs_decimate(words, burst_n, 0, g_x0);
    pss_search(g_x0, n, CS_SHIFTS_WIDE, &h);
    float peak = h.cand[h.best][0].metric;
    s->bursts++;
    s->peak = fmaxf(peak, s->peak);
    if (peak < CS_PSS_MIN) return;
    s->pss++;
    int m = cs_decimate(words, burst_n, CS_DEC / 2, g_x1);
    struct cs_ident best = {0};
    for (int r = 0; r < 3; r++) {
        struct cs_ident id = {0};
        if (h.cand[r][0].metric < CS_PSS_MIN) continue;
        int ok = cs_identify(g_x0, n, g_x1, m, h.cand[r], &id);
        s->secondary = fmaxf(s->secondary, id.sss.metric);
        if (ok == 2 && id.sss.layout == CS_FDD_NORMAL && id.pss.metric >= CS_PSS_MIN &&
            fabsf(id.pss.cfo_hz) <= 50000 && id.sss.metric > best.sss.metric) best = id;
    }
    if (!best.sss.metric) return;
    s->sss++;
    int i = 0;
    while (i < s->used && s->groups[i].pci != best.pci) i++;
    if (i == s->used) s->groups[s->used++].pci = best.pci;
    struct group *g = &s->groups[i];
    g->sum += best.pss.cfo_hz;
    /* CIC delay and half sample phase followed by the normal CP symbol offset. */
    int raw = (best.half ? CS_DEC / 2 : 0) + CS_DEC * best.pss.pos + CS_DEC - 1;
    g->origin = t + (uint64_t)raw * (us / 16) - 104000U - best.sss.sf * ms;
    /* Keep strong PSS/SSS frame anchors in RAM for an independent clock fit. */
    if (anchor_used < (int)(sizeof(anchor_pool) / sizeof(anchor_pool[0]))) {
        anchor_pool[anchor_used++] = (struct anchor){best.pci, g->origin};
        g->anchor_count++;
    }
    g->count++;
    if (g->count >= s->groups[s->best].count) s->best = i;
}

/* A second sampling rate moves images away. Report the result independently of PBCH. */
static void real_cell(struct stats *s, const struct group *g, float cfo)
{
    for (int k = 0; k < 2; k++) {
        uint64_t at = next_at(g->origin + 104000U - 150 * us, 5 * ms), t;
        struct esp_sdr_rx_burst b;
        if (!capture(s, at, true, &b, &t)) continue;
        s->probes++;
        int n = cs_decimate_by(b.words, burst_n, 40, 0, g_x0);
        float peak = cs_pss_peak(g_x0, n, g->pci % 3, cfo);
        s->probe_peak = fmaxf(s->probe_peak, peak);
        if (peak >= 0.25f) s->passes++;
    }
}

/* Convert a decimated PSS lag to the SF5 start on the decoder grid. */
static int pss_start(int lag, int phase)
{
    int raw = phase + CS_DEC * lag + CS_DEC - 1;
    return (raw * 24 + 12) / 25 - 6656;
}

/* Independent timing from the useful PSS start at sample 6656.
 * Bound CP residual to one fifth of a subcarrier and disagreement to one tenth.
 * The following CRS path resets the CFO and uses its own estimate. */
static void pss_cfi(struct stats *s, const uint32_t *words, int pci, int nominal, int cp, bool locked, bool solo_diagnostico)
{
    struct pss_path *p = &s->path;
    struct pss_hit h;
    int n = cs_decimate(words, burst_n, 0, g_x0);
    int m = cs_decimate(words, burst_n, CS_DEC / 2, g_x1);
    pss_search(g_x0, n, CS_SHIFTS_WIDE, &h);
    p->global_peak = fmaxf(p->global_peak, h.cand[h.best][0].metric);
    p->root_peak = fmaxf(p->root_peak, h.cand[pci % 3][0].metric);
    if (!locked) return;
    p->locked++;
    int slot;
    if (esp_sdr_dl_sync_timing(words, burst_n, &slot)) return;
    float cfo = esp_sdr_dl_get_cfo();
    if (!isfinite(cfo)) return;
    /* Evaluate every lag inside the CP window on both phases. A single
     * symbol slice prevents refinement from jumping to a stronger alias. */
    struct cs_ident id = {0};
    bool aligned = false;
    for (int half = 0; half < 2; half++) {
        int phase = half * (CS_DEC / 2), length = half ? m : n;
        const float *samples = half ? g_x1 : g_x0;
        for (int lag = 0; lag + CS_PSS_LEN <= length; lag++) {
            if (abs(pss_start(lag, phase) - cp) >= 40) continue;
            struct pss_cand cand = {.nid2 = pci % 3, .cfo_hz = cfo};
            pss_refine(samples + 2 * lag, CS_PSS_LEN, &cand);
            cand.pos += lag;
            int refined = pss_start(cand.pos, phase);
            if (abs(refined - cp) >= 40 || !isfinite(cand.cfo_hz)) continue;
            aligned = true;
            if (refined < 0 || abs(refined - nominal) >= 80) continue;
            if (cand.metric > id.pss.metric) {
                id.pss = cand;
                id.half = half != 0;
            }
        }
    }
    if (!aligned) return;
    p->aligned++;
    if (!(id.pss.metric > 0)) return;
    p->nominal++;
    int start = pss_start(id.pss.pos, id.half ? CS_DEC / 2 : 0);
    /* Rank all SSS layouts and groups before checking the expected cell. */
    sss_detect(id.half ? g_x1 : g_x0, id.half ? m : n, &id.pss, &id.sss);
    p->peak = fmaxf(p->peak, id.pss.metric);
    p->secondary = fmaxf(p->secondary, id.sss.metric);
    if (!(id.pss.metric >= CS_PSS_MIN)) return;
    p->strong++;
    if (!(id.sss.metric >= CS_SSS_MIN && id.sss.metric >= 1.8f * id.sss.second)) return;
    p->identified++;
    if (3 * id.sss.nid1 + id.pss.nid2 != pci) return;
    p->same++;
    if (id.sss.layout != CS_FDD_NORMAL || id.sss.sf != 5) return;
    p->sf5++;
    float delta = fabsf(cfo - id.pss.cfo_hz);
    p->delta_max = fmaxf(p->delta_max, delta);
    if (fabsf(cfo) > 3000.0f) return;
    p->residual++;
    if (delta > 1500.0f) return;
    p->compatible++;
    if (solo_diagnostico) return;
    struct cfi_pair result;
    int rc = esp_sdr_cfi4(words, burst_n, start, &result);
    if (rc) { failure(s, rc); return; }
    p->synced++;
    p->controls += result.control != 0;
    p->histogram[result.control ? 0 : result.value]++;
    p->control_score = fmaxf(p->control_score, result.control_score);
    if (result.score > p->score) {
        p->score = result.score;
        p->margin = result.margin;
    }
}

/* Target SF5 of even frames only. Preserve phase when skipping busy periods. */
static void read_cfi(struct stats *s, const struct group *g, uint64_t frame, int sfn)
{
    uint64_t origin = frame + (sfn & 1) * frame_cycles + 5 * ms;
    for (int i = 0; i < attempts; i++) {
        uint64_t at = next_at(origin, 2 * frame_cycles), t;
        struct esp_sdr_rx_burst b;
        if (!capture(s, at - 20 * us, false, &b, &t)) continue;
        s->captures++;
        int64_t offset = (int64_t)at - (int64_t)t - 2100;
        if (offset < 0 || offset > 40 * us) continue;
        int nominal = lround((double)offset * 15.36 / us);
        s->timing_ok++;
        bool locked;
        int cp = esp_sdr_dl_refine_cp_status(b.words, burst_n, nominal, 224, false, &locked);
        pss_cfi(s, b.words, g->pci, nominal, cp, locked, false);
        int start, sf;
        float coherence;
        esp_sdr_dl_set_cfo(0);
        int rc = esp_sdr_dl_sync(b.words, burst_n, &start, &sf, &coherence, NULL);
        /* Independent checks on all finite SF5 estimates expose timing failures. */
        if (rc || !isfinite(coherence)) { s->sync_error++; continue; }
        if (sf != 5) continue;
        if (!s->sf5 || coherence > s->coh_max) s->coh_max = coherence;
        s->sf5++;
        s->coh_sum += coherence;
        float fine_coh = 0, fine_delta = 0;
        if (reloj_crs_fino(b.words, burst_n, start, sf, &fine_coh, &fine_delta) == 0 && isfinite(fine_coh) && isfinite(fine_delta)) {
            if (s->crs_fine_pairs < attempts) {
                s->fine_before_each[s->crs_fine_pairs] = coherence;
                s->fine_after_each[s->crs_fine_pairs] = fine_coh;
                s->fine_delta_each[s->crs_fine_pairs] = fine_delta;
            }
            s->crs_fine_pairs++;
            s->fine_coh_before += coherence;
            s->fine_coh_after += fine_coh;
            s->fine_delta += fine_delta;
        }
        bool good = coherence >= 0.8f, aligned = abs(start - cp) < 40;
        bool near_grid = abs(start - nominal) < 80, finite_cfo = isfinite(esp_sdr_dl_get_cfo());
        if (s->ab_pairs < attempts) {
            float ppm = 0, uncertainty = 0; int anchors = 0;
            int reason = 0;
            bool fit = clock_fit(g, &ppm, &uncertainty, &anchors, &reason);
            if (reason == 1) s->drift_excl_short++;
            else if (reason == 2) s->drift_excl_spread++;
            else if (reason == 3) s->drift_excl_holdout++;
            else if (reason == 4) s->drift_excl_uncertainty++;
            s->drift_ppm = ppm; s->drift_uncertainty = uncertainty; s->drift_anchors = anchors;
            uint64_t age = at > g->origin ? at - g->origin : 0;
            s->drift_age = age;
            if (fit && uncertainty * (double)age / 1e6 * 0.064 <= 40.0) {
                int b_offset = (int)lround(0.064 * (double)age * ppm / 1e6);
                float saved_cfo = esp_sdr_dl_get_cfo();
                bool locked_a = false, locked_b = false;
                int cp_a = esp_sdr_dl_refine_cp_status(b.words, burst_n, nominal, 224, false, &locked_a);
                int cp_b = esp_sdr_dl_refine_cp_status(b.words, burst_n, nominal + b_offset, 224, false, &locked_b);
                pss_pair_diagnostic(b.words, g->pci, nominal, nominal + b_offset, cp_a, cp_b,
                                    locked_a, locked_b, &diag_a, &diag_b);
                esp_sdr_dl_set_cfo(saved_cfo);
                s->ab_error_a[s->ab_pairs] = abs(nominal - start);
                s->ab_error_b[s->ab_pairs] = abs(nominal + b_offset - start);
                s->ab_err_a += s->ab_error_a[s->ab_pairs];
                s->ab_err_b += s->ab_error_b[s->ab_pairs];
                s->ab_pairs++;
            } else {
                s->ab_excluded++;
                if (fit) s->drift_excl_uncertainty++;
            }
        }
        s->coh_ok += good;
        /* Count CP alignment only for a valid locked SF5 CRS estimate. */
        s->cp_ok += locked && aligned;
        s->nominal_ok += near_grid;
        s->cfo_ok += finite_cfo;
        if (!locked || !good || !aligned || !near_grid || !finite_cfo) continue;
        struct cfi_pair result;
        rc = esp_sdr_cfi4(b.words, burst_n, start, &result);
        if (rc) { failure(s, rc); continue; }
        s->synced++;
        s->controls += result.control != 0;
        s->histogram[result.control ? 0 : result.value]++;
        s->control_score = fmaxf(s->control_score, result.control_score);
        if (result.score > s->score) {
            s->score = result.score;
            s->margin = result.margin;
        }
    }
}

/* One PCI and one corrected tune for all six subframe zero opportunities. */
static void read_mib(struct stats *s, const struct group *g, long khz, float cfo)
{
    struct observation seen[attempts];
    int32_t saved = esp_sdr_get_freq_corr_ppb();
    int32_t correction = lroundf(cfo * 1e6f / khz);
    int rc = esp_sdr_set_freq_corr_ppb(saved - correction);
    if (rc) failure(s, rc);
    else {
        sdr_sleep_ms(2);
        esp_sdr_dl_set_pci(g->pci);
    }
    for (int k = 0; !rc && k < attempts && !s->confirmed; k++) {
        uint64_t at = next_at(g->origin, frame_cycles), t;
        struct esp_sdr_rx_burst b;
        if (!capture(s, at - 20 * us, false, &b, &t)) continue;
        /* Convert the measured start to the decoder grid using the S3 capture delay. */
        int64_t offset = (int64_t)at - (int64_t)t - 2100;
        if (offset < -20 * us || offset > 40 * us) { failure(s, -ETIME); continue; }
        int nominal = lround((double)offset * 15.36 / us);
        int start = esp_sdr_dl_refine_cp(b.words, burst_n, nominal);
        int fst, sf;
        float coherence;
        esp_sdr_dl_set_cfo(0);
        int sync = esp_sdr_dl_sync(b.words, burst_n, &fst, &sf, &coherence, NULL);
        if (!sync && sf == 0 && coherence >= 0.8f && abs(fst - start) < 40 &&
            isfinite(esp_sdr_dl_get_cfo())) {
            start = fst;
            s->precise++;
        } else {
            /* Discard the failed CRS estimate and retain only PPB quantization error. */
            esp_sdr_dl_set_cfo(cfo - correction * 1e-6f * khz);
            if (sync < 0) failure(s, sync);
        }
        struct observation current = {.frame = (at - g->origin) / frame_cycles};
        s->tries++;
        int result = esp_sdr_mib_decode(b.words, burst_n, start, &current.mib);
        if (result < 0) failure(s, result);
        if (result != 1) continue;
        s->crc++;
        if (!usable(&current.mib)) { failure(s, -EBADMSG); continue; }
        for (int i = 0; i < s->valid; i++) {
            if (!coherent(&seen[i], &current)) continue;
            s->confirmed = 1;
            s->nprb = current.mib.nprb;
            s->ports = current.mib.ports;
            if (s->passes && s->nprb == 50 && s->ports == 4)
                read_cfi(s, g, at, current.mib.sfn);
            break;
        }
        seen[s->valid++] = current;
    }
    esp_sdr_dl_set_cfo(0);
    esp_sdr_dl_set_pci(0);
    rc = esp_sdr_set_freq_corr_ppb(saved);
    if (rc) failure(s, rc);
}

/* Cover the five millisecond period and return only aggregate diagnostics. */
static void receive(long khz, int rounds)
{
    anchor_used = 0;
    diag_a = (struct diag_counts){0};
    diag_b = (struct diag_counts){0};
    int64_t begin = esp_timer_get_time();
    long mhz = (khz + 500) / 1000;
    esp_sdr_fofs_khz = khz - mhz * 1000;
    int rc = esp_sdr_set_freq(mhz);
    if (rc) { printf("ERR tune=%d\n", rc); return; }
    sdr_sleep_ms(2);
    struct stats s = {0};
    uint64_t base = sdr_cycles64();
    for (int k = 0; k < rounds * phases; k++) {
        uint64_t at = next_at(base + (k % phases) * 17U * ms / 20U, 5 * ms), t;
        struct esp_sdr_rx_burst b;
        if (capture(&s, at, false, &b, &t)) observe(b.words, t, &s);
    }
    struct group g = s.groups[s.best];
    float cfo = g.count ? g.sum / g.count : 0;
    if (g.count) {
        real_cell(&s, &g, cfo);
        read_mib(&s, &g, khz, cfo);
    }
    const struct pss_path *p = &s.path;
    const char *check = !g.count ? "skip" : s.passes ? "pass" : s.probes ? "miss" : "error";
    char ab_a[48] = "", ab_b[48] = "", coh_pairs[240] = "";
    for (int i = 0; i < s.ab_pairs; i++) {
        size_t used = strlen(ab_a);
        snprintf(ab_a + used, sizeof(ab_a) - used, "%s%d", i ? "," : "", s.ab_error_a[i]);
        used = strlen(ab_b);
        snprintf(ab_b + used, sizeof(ab_b) - used, "%s%d", i ? "," : "", s.ab_error_b[i]);
    }
    for (int i = 0; i < s.crs_fine_pairs; i++) {
        size_t used = strlen(coh_pairs);
        snprintf(coh_pairs + used, sizeof(coh_pairs) - used, "%s%.5f/%.5f/%+.1f", i ? "," : "",
                 s.fine_before_each[i], s.fine_after_each[i], s.fine_delta_each[i]);
    }
    printf("MIB bursts=%d pss=%d sss=%d matches=%d pss_max=%.4f sss_max=%.4f cfo_hz=%.0f "
           "real_cell=%s probes40=%d hits40=%d peak40=%.4f attempts=%d precise=%d crc=%d "
           "valid=%d confirmed=%d nprb=%d ports=%d "
           "cfi_cap=%d cfi_sync=%d cfi_reject=%d cfi1=%d cfi2=%d cfi3=%d "
           "timing_ok=%d sync_error=%d sf5_count=%d coh_max=%.3f coh_mean=%.3f "
           "coh_ok=%d cp_ok=%d nominal_ok=%d cfo_ok=%d "
           "cfi_peak=%.3f margin=%.3f neg_hits=%d neg_peak=%.3f "
           "p_global=%.3f p_root=%.3f p_strong=%d p_ident=%d p_same=%d p_sf5=%d p_lock=%d p_cp=%d p_nom=%d "
           "p_res=%d p_cfo=%d p_pss_max=%.3f p_sss_max=%.3f p_delta_max=%.1f "
           "p_sync=%d p_reject=%d p_cfi1=%d p_cfi2=%d p_cfi3=%d "
           "p_peak=%.3f p_margin=%.3f p_neg_hits=%d p_neg_peak=%.3f "
           "ab_pairs=%d ab_excl=%d ab_err_a=%.2f ab_err_b=%.2f ab_vec_a=%s ab_vec_b=%s "
           "ab_lock_a=%d ab_lock_b=%d ab_cp_a=%d ab_cp_b=%d ab_pss_a=%d ab_pss_b=%d ab_sss_a=%d ab_sss_b=%d "
           "drift_ppm=%.2f drift_age_ms=%llu drift_unc=%.2f drift_anchors=%d "
           "drift_excl_short=%d drift_excl_spread=%d drift_excl_holdout=%d drift_excl_unc=%d "
           "fine_pairs=%d fine_coh0=%.3f fine_coh1=%.3f fine_delta_hz=%.1f fine_vec=%s "
           "errors=%d last_error=%d elapsed_ms=%lld stack=%u\n",
           s.bursts, s.pss, s.sss, g.count, s.peak, s.secondary, cfo, check, s.probes, s.passes,
           s.probe_peak, s.tries, s.precise, s.crc, s.valid, s.confirmed, s.nprb, s.ports,
           s.captures, s.synced, s.histogram[0], s.histogram[1], s.histogram[2], s.histogram[3],
           s.timing_ok, s.sync_error, s.sf5, s.coh_max, s.sf5 ? s.coh_sum / s.sf5 : 0,
           s.coh_ok, s.cp_ok, s.nominal_ok, s.cfo_ok,
           s.score, s.margin, s.controls, s.control_score,
           p->global_peak, p->root_peak, p->strong, p->identified, p->same, p->sf5, p->locked, p->aligned, p->nominal,
           p->residual, p->compatible, p->peak, p->secondary, p->delta_max,
           p->synced, p->histogram[0], p->histogram[1], p->histogram[2], p->histogram[3],
           p->score, p->margin, p->controls, p->control_score,
           s.ab_pairs, s.ab_excluded, s.ab_pairs ? s.ab_err_a / s.ab_pairs : 0,
           s.ab_pairs ? s.ab_err_b / s.ab_pairs : 0, ab_a, ab_b,
           diag_a.locked, diag_b.locked, diag_a.aligned, diag_b.aligned,
           diag_a.strong, diag_b.strong, diag_a.identified, diag_b.identified,
           s.drift_ppm, (unsigned long long)(s.drift_age / ms), s.drift_uncertainty, s.drift_anchors,
           s.drift_excl_short, s.drift_excl_spread, s.drift_excl_holdout, s.drift_excl_uncertainty,
           s.crs_fine_pairs, s.crs_fine_pairs ? s.fine_coh_before / s.crs_fine_pairs : 0,
           s.crs_fine_pairs ? s.fine_coh_after / s.crs_fine_pairs : 0,
           s.crs_fine_pairs ? s.fine_delta / s.crs_fine_pairs : 0, coh_pairs,
           s.errors, s.last_error, (long long)((esp_timer_get_time() - begin) / 1000),
           (unsigned)uxTaskGetStackHighWaterMark(NULL));
}

/* Require an explicit tune and bounded count on each command. */
static void command(char *line)
{
    char *tail;
    if (strncmp(line, "mib ", 4)) { puts("ERR command"); return; }
    long khz = strtol(line + 4, &tail, 10);
    if (*tail != ' ' || khz < 1840000 || khz > 2780000) { puts("ERR frequency"); return; }
    long rounds = strtol(tail, &tail, 10);
    if (*tail || rounds < 1 || rounds > max_rounds) { puts("ERR rounds"); return; }
    receive(khz, rounds);
}


/* Pin timing and capture to one CPU. Discard malformed lines in full. */
static void receiver(void *arg)
{
    int rc = esp_sdr_set_freq_corr_ppb(0);
    if (!rc) rc = esp_sdr_init();
    if (!rc) rc = esp_sdr_rx_set_lpf(0);
    if (!rc) rc = esp_sdr_rx_set_gain(40);
    g_x0 = malloc(4096 * sizeof(float));
    if (rc || !g_x0 || pss_init()) {
        printf("ERR init=%d\n", rc ? rc : -ENOMEM);
        fflush(stdout);
        vTaskDelete(NULL);
        return;
    }
    g_x1 = g_x0 + 2048;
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
    if (xTaskCreatePinnedToCore(receiver, "receiver", 24576, NULL, 5, NULL, 1) != pdPASS)
        puts("ERR task");
}
