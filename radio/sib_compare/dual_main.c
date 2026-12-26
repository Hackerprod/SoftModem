/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Public broadcast RX. Timing and SI from NoModem 961c3ac cell_scan scan.c. */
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
       attempts = 6, rx_bias = 2100, cp_span = 400 };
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

struct pss_path {
    int strong, identified, same, sf5, locked, aligned, nominal, residual, compatible;
    int synced, histogram[4], controls;
};
struct stats {
    struct pss_path path;
    int bursts, errors, pss;
    int probes, passes, tries, crc, valid, confirmed, supported, precise, mib_retry;
    int pbch_err13, pbch_err21, retry_err13, retry_err21;
    int captures, synced, histogram[4], controls;
    int timing_ok, sync_error, sf5, coh_ok, cp_ok, nominal_ok, cfo_ok;
    int upstream[4], wrong, observed, invalid, grants;
    int regs, si_attempts, si_retry, si_errors, si_crc, sib1, sib1_with_cfi;
    int strong, weak, direct, candidates, anchor, consensus, alloc_error, ppb;
    int mc_attempts, mc_crc, mc_valid, mc_confirmed, mc_supported, mc_reject, mc_errors;
    int si_source, pbch_captures, nm_reject;
    unsigned age_ms, probe2_ms, pbch_ms;
    struct group selected;
};

#include "anchor.h"
#include "consensus.h"

/* One worker owns both arms and clears the shared sweep after each command. */
static struct match_pool pool;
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
static uint64_t projected_at(uint64_t origin, unsigned nominal, int ppb, uint64_t *index)
{
    uint64_t limit = sdr_cycles64() + 2 * ms;
    double period = nominal * (1.0 + ppb * 1e-9);
    uint64_t steps = limit > origin ? (uint64_t)ceil((limit - origin) / period) : 0;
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
    record_pick(&pool, &pick, origin);
}

/* A second sampling rate moves images away. Report the result independently of PBCH. */
static void real_cell(struct stats *s, const struct group *g, float cfo)
{
    for (int k = 0; k < 2; k++) {
        uint64_t at = projected_at(g->origin + 104000U - 150 * us, 5 * ms, s->ppb, NULL), t;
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

/* Convert a decimated PSS lag to the SF5 start on the decoder grid. */
static int pss_start(int lag, int phase)
{
    int raw = phase + CS_DEC * lag + CS_DEC - 1;
    return (raw * 24 + 12) / 25 - 6656;
}

/* Independent timing from the useful PSS start at sample 6656.
 * Bound CP residual to one fifth of a subcarrier and disagreement to one tenth.
 * The following CRS path resets the CFO and uses its own estimate. */
static void pss_cfi(struct stats *s, const uint32_t *words, int pci, int nominal, int cp, bool locked)
{
    struct pss_path *p = &s->path;
    int n = cs_decimate(words, burst_n, 0, g_x0);
    int m = cs_decimate(words, burst_n, CS_DEC / 2, g_x1);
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
    if (!(id.pss.metric >= CS_PSS_MIN)) return;
    p->strong++;
    if (!(id.sss.metric >= CS_SSS_MIN && id.sss.metric >= 1.8f * id.sss.second)) return;
    p->identified++;
    if (3 * id.sss.nid1 + id.pss.nid2 != pci) return;
    p->same++;
    if (id.sss.layout != CS_FDD_NORMAL || id.sss.sf != 5) return;
    p->sf5++;
    float delta = fabsf(cfo - id.pss.cfo_hz);
    if (fabsf(cfo) > 3000.0f) return;
    p->residual++;
    if (delta > 1500.0f) return;
    p->compatible++;
    struct cfi_pair result;
    int rc = esp_sdr_cfi4(words, burst_n, start, &result);
    if (rc) { failure(s, rc); return; }
    p->synced++;
    p->controls += result.control != 0;
    p->histogram[result.control ? 0 : result.value]++;
}

/* PR21 uses a candidate CRS start for decoding. A candidate never substitutes
 * for the stricter coherence and timing tests used to count PCFICH. */
static bool candidate(int sf, int target, int start, float coherence)
{
    return sf == target && isfinite(coherence) && coherence >= 0.4f &&
           start >= 0 && start < burst_n - 160 && isfinite(esp_sdr_dl_get_cfo());
}

/* Count only PCFICH decisions surviving the wrong subframe control. */
static bool crs_cfi(struct stats *s, const uint32_t *words, int start, int cp,
                    int nominal, float coherence)
{
    bool good = coherence >= 0.8f, aligned = abs(start - cp) < 40;
    bool near_grid = abs(start - nominal) < 80, finite_cfo = isfinite(esp_sdr_dl_get_cfo());
    s->coh_ok += good;
    s->cp_ok += aligned;
    s->nominal_ok += near_grid;
    s->cfo_ok += finite_cfo;
    if (!good || !aligned || !near_grid || !finite_cfo) return false;
    struct cfi_pair result;
    int rc = esp_sdr_cfi4(words, burst_n, start, &result);
    if (rc) { failure(s, rc); return false; }
    s->synced++;
    s->controls += result.control != 0;
    s->histogram[result.control ? 0 : result.value]++;
    return !result.control && result.value != 0;
}

/* Discard decoded public fields once the parser verdict has been counted. */
static void discard(void *data, size_t size)
{
    volatile unsigned char *p = data;
    while (size--) *p++ = 0;
}

/* One outcome per SF5 capture. The CP retry shares its original denominator.
 * A positive length means the public SI grant and transport CRC succeeded. */
static void read_si(struct stats *s, const uint32_t *words, int cp, int start,
                    float fallback_cfo, bool accepted_cfi)
{
    uint8_t payload[128];
    struct sib1_info info;
    s->si_attempts++;
    /* The upstream correlator always selects a word. Record its separate
     * high confidence diagnostic and a wrong subframe, never as strict CFI. */
    int v = 0, other = 0;
    float q = 0, bad = 0;
    if (esp_sdr_pcfich(words, burst_n, start, 5, &v, &q) ||
        esp_sdr_pcfich(words, burst_n, start, 6, &other, &bad) ||
        !isfinite(q) || !isfinite(bad) || v < 1 || v > 3) s->invalid++;
    else {
        s->observed++;
        s->wrong += bad >= 0.9f;
        s->upstream[q >= 0.9f && bad < 0.9f ? v : 0]++;
    }
    extern unsigned public_grants;
    unsigned before = public_grants;
    int len = esp_sdr_si_from_capture(words, burst_n, start, 5, payload, sizeof(payload));
    if (len < 0) s->si_errors++;
    if (len <= 0 && start != cp) {
        s->si_retry++;
        esp_sdr_dl_set_cfo(fallback_cfo);
        len = esp_sdr_si_from_capture(words, burst_n, cp, 5, payload, sizeof(payload));
        if (len < 0) s->si_errors++;
    }
    s->grants += public_grants != before;
    if (len > 0) {
        s->si_crc++;
        if (sib1_cell(payload, len, &info) == 0) {
            s->sib1++;
            /* Same capture only. The SI decoder selects its own control hypothesis. */
            s->sib1_with_cfi += accepted_cfi;
        }
    }
    discard(&info, sizeof(info));
    discard(payload, sizeof(payload));
}

/* Use the measured MIB start for even frame SF5. Restore the independent
 * carrier estimate after the PSS diagnostic and before a CP fallback. */
static void read_cfi(struct stats *s, uint64_t frame, int sfn, int pci)
{
    uint64_t origin = frame + (sfn & 1) * frame_cycles + 5 * ms;
    float fallback_cfo = esp_sdr_dl_get_cfo();
    for (int i = 0; i < attempts; i++) {
        uint64_t at = projected_at(origin, 2 * frame_cycles, s->ppb, NULL), t;
        struct esp_sdr_rx_burst b;
        if (!capture(s, at - 20 * us, false, &b, &t)) continue;
        s->captures++;
        int64_t offset = (int64_t)at - (int64_t)t - rx_bias;
        if (offset < 0 || offset > 40 * us) continue;
        int nominal = lround((double)offset * 15.36 / us);
        s->timing_ok++;
        bool locked;
        int cp = esp_sdr_dl_refine_cp_status(b.words, burst_n, nominal, cp_span, false, &locked);
        pss_cfi(s, b.words, pci, nominal, cp, locked);
        int start = -1, sf = -1;
        float coherence = 0;
        esp_sdr_dl_set_cfo(0);
        int rc = esp_sdr_dl_sync(b.words, burst_n, &start, &sf, &coherence, NULL);
        bool accepted = false;
        if (rc || !isfinite(coherence)) s->sync_error++;
        else if (sf == 5) {
            s->sf5++;
            accepted = crs_cfi(s, b.words, start, cp, nominal, coherence);
        }
        if (!s->regs) continue;
        if (!rc && candidate(sf, 5, start, coherence)) {
            start = esp_sdr_dl_refine_cp_status(b.words, burst_n, start, cp_span, false, NULL);
        } else {
            start = cp;
            esp_sdr_dl_set_cfo(fallback_cfo);
        }
        read_si(s, b.words, cp, start, fallback_cfo, accepted);
        fallback_cfo = esp_sdr_dl_get_cfo();
    }
}

/* Each decoder keeps its own observations and the last compatible pair.
 * The saved CFO and actual successful start stay linked to that pair. */
struct history {
    struct observation seen[attempts];
    struct esp_sdr_mib selected;
    uint64_t measured;
    float cfo;
};

/* Apply identical confirmation rules including skipped frames and rollover. */
static void remember(struct history *h, const struct observation *current, uint64_t t,
                     int start, int *valid, int *confirmed, int *supported)
{
    for (int i = 0; i < *valid; i++) {
        if (!coherent(&h->seen[i], current)) continue;
        *confirmed = 1;
        if (current->mib.nprb == 50 && current->mib.ports == 4) {
            *supported = 1;
            h->selected = current->mib;
            h->measured = t + rx_bias + llround((double)start * us / 15.36);
            h->cfo = esp_sdr_dl_get_cfo();
        }
        break;
    }
    h->seen[(*valid)++] = *current;
}

/* NoModem keeps the original CRS selection and independent CP retry. */
static void decode_nm(struct stats *s, struct history *h, const uint32_t *words,
                      uint64_t at, uint64_t t, uint64_t index)
{
    esp_sdr_dl_set_cfo(0);
    /* Convert the measured start to the decoder grid using the S3 capture delay. */
    int64_t offset = (int64_t)at - (int64_t)t - rx_bias;
    if (offset < -20 * us || offset > 40 * us) { s->nm_reject++; failure(s, -ETIME); return; }
    int nominal = lround((double)offset * 15.36 / us);
    int cp = esp_sdr_dl_refine_cp_status(words, burst_n, nominal, cp_span, false, NULL);
    int fst = -1, sf = -1;
    float coherence = 0;
    esp_sdr_dl_set_cfo(0);
    int sync = esp_sdr_dl_sync(words, burst_n, &fst, &sf, &coherence, NULL);
    bool crs = !sync && candidate(sf, 0, fst, coherence);
    int start = cp;
    if (crs) {
        start = esp_sdr_dl_refine_cp_status(words, burst_n, fst, cp_span, false, NULL);
        if (coherence >= 0.8f && abs(fst - cp) < 40) s->precise++;
    } else esp_sdr_dl_set_cfo(0);
    struct observation current = {.frame = index};
    s->tries++;
    int result = esp_sdr_mib_decode(words, burst_n, start, &current.mib);
    /* Preserve the primary outcome even if the CP retry succeeds. */
    s->pbch_err13 += result == -13;
    s->pbch_err21 += result == -21;
    if (result != 1 && crs && start != cp) {
        s->mib_retry++;
        start = cp;
        esp_sdr_dl_set_cfo(0);
        result = esp_sdr_mib_decode(words, burst_n, start, &current.mib);
        s->retry_err13 += result == -13;
        s->retry_err21 += result == -21;
    }
    if (result < 0) failure(s, result);
    if (result != 1) return;
    s->crc++;
    if (!usable(&current.mib)) { failure(s, -EBADMSG); return; }
    remember(h, &current, t, start, &s->valid, &s->confirmed, &s->supported);
}

/* Adapt mcrx01 rx_scan.inc branch 2 to the already projected grid.
 * The measured timestamp needs no additional drift term or bias subtraction. */
static void decode_mc(struct stats *s, struct history *h, const uint32_t *words,
                      uint64_t at, uint64_t t, uint64_t index, float residual)
{
    esp_sdr_dl_set_cfo(residual);
    int64_t offset = (int64_t)at - (int64_t)t;
    int nominal = (int)lround((double)offset * 0.064);
    if (nominal < 0 || nominal > 640) { s->mc_reject++; return; }
    int cp = esp_sdr_dl_refine_cp_status(words, burst_n, nominal, 224, false, NULL);
    if (cp < 0 || cp > 640) { s->mc_reject++; return; }
    esp_sdr_dl_set_cfo(residual);
    struct observation current = {.frame = index};
    s->mc_attempts++;
    int result = esp_sdr_mib_decode(words, burst_n, cp, &current.mib);
    if (result < 0) s->mc_errors++;
    if (result != 1) return;
    s->mc_crc++;
    if (!usable(&current.mib)) { s->mc_errors++; return; }
    remember(h, &current, t, cp, &s->mc_valid, &s->mc_confirmed, &s->mc_supported);
}

/* One PCI and one corrected tune for all six subframe zero opportunities. */
static void read_mib(struct stats *s, const struct group *g, long khz, float cfo)
{
    struct history nm = {0}, mc = {0};
    int32_t saved = esp_sdr_get_freq_corr_ppb();
    int32_t correction = lroundf(cfo * 1e6f / khz);
    float residual = g->sum - correction * 1e-6f * khz;
    int rc = esp_sdr_set_freq_corr_ppb(saved - correction);
    if (rc) failure(s, rc);
    else {
        sdr_sleep_ms(2);
        esp_sdr_dl_set_pci(g->pci);
    }
    for (int k = 0; !rc && k < attempts; k++) {
        uint64_t index, t;
        uint64_t at = projected_at(g->origin, frame_cycles, s->ppb, &index);
        /* Measure the first scheduled frame boundary before the capture lead. */
        if (k == 0) s->pbch_ms = (unsigned)((at - g->origin) / ms);
        struct esp_sdr_rx_burst b;
        if (!capture(s, at - 20 * us, false, &b, &t)) continue;
        /* Alternate by complete capture so a missed slot cannot skew order. */
        bool mc_first = (s->pbch_captures++ & 1) != 0;
        if (mc_first) decode_mc(s, &mc, b.words, at, t, index, residual);
        decode_nm(s, &nm, b.words, at, t, index);
        if (!mc_first) decode_mc(s, &mc, b.words, at, t, index, residual);
        esp_sdr_dl_set_cfo(0);
    }
    /* Defer SF5 until both histories are complete. Prefer MC in a tie. */
    if (s->passes && (s->mc_supported || s->supported)) {
        const struct history *source = s->mc_supported ? &mc : &nm;
        const struct esp_sdr_mib *m = &source->selected;
        s->si_source = s->mc_supported ? 2 : 1;
        esp_sdr_dl_set_cfo(source->cfo);
        esp_sdr_dl_set_ports(m->ports);
        s->regs = esp_sdr_cell_regs_build(g->pci, m->phich_res, m->phich_ext, m->ports) == 0;
        if (!s->regs) failure(s, -EINVAL);
        read_cfi(s, source->measured, m->sfn, g->pci);
        esp_sdr_dl_set_ports(2);
    }
    discard(&nm, sizeof(nm));
    discard(&mc, sizeof(mc));
    esp_sdr_dl_set_cfo(0);
    esp_sdr_dl_set_pci(0);
    rc = esp_sdr_set_freq_corr_ppb(saved);
    if (rc) failure(s, rc);
    else sdr_sleep_ms(2);
}

/* The ceiling stays at 72. Immediate mode may use fewer bursts. */
static void report(int arm)
{
    const struct stats *s = &arms[arm];
    const struct pss_path *p = &s->path;
    /* Task lifetime low water mark after the measurement. */
    unsigned stack_min = (unsigned)uxTaskGetStackHighWaterMark(NULL);
    printf("MIB scheduled=%d bursts=%d pss=%d sss=%d matches=%d weak=%d strong_matches=%d weak_matches=%d probes40=%d hits40=%d "
           "attempts=%d precise=%d mib_retry=%d crc=%d valid=%d confirmed=%d supported=%d "
           "cfi_cap=%d cfi_sync=%d cfi_reject=%d cfi1=%d cfi2=%d cfi3=%d neg_hits=%d "
           "timing_ok=%d sync_error=%d sf5_count=%d coh_ok=%d cp_ok=%d nominal_ok=%d cfo_ok=%d "
           "p_strong=%d p_ident=%d p_same=%d p_sf5=%d p_lock=%d p_cp=%d p_nom=%d "
           "p_res=%d p_cfo=%d p_sync=%d p_reject=%d p_cfi1=%d p_cfi2=%d p_cfi3=%d p_neg_hits=%d "
           "observed=%d invalid=%d up1=%d up2=%d up3=%d wrong=%d grants=%d regs=%d si_attempts=%d si_retry=%d si_errors=%d si_crc=%d sib1=%d sib1_with_cfi=%d "
           "pbch_err13=%d pbch_err21=%d retry_err13=%d retry_err21=%d "
           "heap_before=%u largest_before=%u heap_after=%u largest_after=%u "
           "heap_init=%u largest_init=%u stack_min=%u "
           "arm=%d direct=%d candidates=%d anchor=%d consensus=%d age_ms=%u probe2_ms=%u pbch_ms=%u alloc_error=%d "
           "mc_attempts=%d mc_crc=%d mc_valid=%d mc_confirmed=%d mc_supported=%d mc_reject=%d mc_errors=%d "
           "si_source=%d pbch_captures=%d nm_reject=%d errors=%d\n",
           ANCHOR_CAPACITY, s->bursts, s->pss, s->strong, s->selected.count, s->weak,
           s->strong ? s->selected.count : 0, s->strong ? 0 : s->selected.count, s->probes, s->passes,
           s->tries, s->precise, s->mib_retry, s->crc, s->valid, s->confirmed, s->supported,
           s->captures, s->synced, s->histogram[0], s->histogram[1], s->histogram[2], s->histogram[3], s->controls,
           s->timing_ok, s->sync_error, s->sf5, s->coh_ok, s->cp_ok, s->nominal_ok, s->cfo_ok,
           p->strong, p->identified, p->same, p->sf5, p->locked, p->aligned, p->nominal,
           p->residual, p->compatible, p->synced, p->histogram[0], p->histogram[1], p->histogram[2],
           p->histogram[3], p->controls, s->observed, s->invalid, s->upstream[1], s->upstream[2], s->upstream[3], s->wrong, s->grants, s->regs, s->si_attempts, s->si_retry, s->si_errors, s->si_crc,
           s->sib1, s->sib1_with_cfi, s->pbch_err13, s->pbch_err21, s->retry_err13, s->retry_err21,
           before_arena.free_bytes, before_arena.largest, after_arena.free_bytes, after_arena.largest,
           after_init.free_bytes, after_init.largest, stack_min, arm, s->direct, s->candidates,
           s->anchor, s->consensus, s->age_ms, s->probe2_ms, s->pbch_ms, s->alloc_error,
           s->mc_attempts, s->mc_crc, s->mc_valid, s->mc_confirmed, s->mc_supported, s->mc_reject,
           s->mc_errors, s->si_source, s->pbch_captures, s->nm_reject, s->errors);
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
    const struct group *g = &s->selected;
    if (g->count) {
        if (esp_sdr_get_freq_corr_ppb() != 0) failure(s, -EIO);
        else {
            float cfo = g->sum / g->count;
            real_cell(s, g, cfo);
            read_mib(s, g, khz, cfo);
        }
    }
    report(1);
    discard(arms, sizeof(arms));
    discard(anchors, sizeof(anchors));
    discard(&pool, sizeof(pool));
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
