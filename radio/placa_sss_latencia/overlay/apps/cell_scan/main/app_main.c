/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Passive LTE SF0 MIB synchronization. */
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
enum { burst_n = ESP_SDR_SAMPLES_MAX, phases = 12, max_rounds = 16,
       us = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ, ms = 1000 * us, frame_cycles = 10 * ms,
       opportunities = 16 };
static float *g_x0, *g_x1;

struct group { int pci, count; float sum; uint64_t origin; };
struct phase_stats { int captures, failures, pss, any_single, lost_single, sf0_bursts, accepted, skips; uint64_t duration_ms; };
struct stats {
    struct group groups[phases * max_rounds];
    int used, best, bursts, pss, sss, norm_matches, errors, last_error;
    float peak, secondary;
    /* Aggregate candidate telemetry without exposing cell identifiers. */
    int sf0_bursts, sf0_candidates, sf0_lost_global;
    int raw_total, raw_absent, raw_sss_low, raw_ratio_low, raw_layout_bad;
    int raw_cfo_bad, raw_pss_bad, raw_sf_bad;
    int probes, hits, attempts, skipped;
    int pss_hits, pss_tries, pss_samples[16], pss_sample_n;
    struct phase_stats phase[2];
    float pss_peak;
};
struct mib_branch {
    struct observation seen[opportunities];
    int count, samples, coherent, wraps, delta_one, negative, interblock, streak, max_streak;
    int tracked_interblock;
    int cp_locked, reject, errors, crc, valid, confirmed;
    int nprb, ports;
};

/* Retain the last failure code while counting every operational error. */
static void failure(struct stats *s, int rc)
{
    s->errors++;
    s->last_error = rc;
}

/* Capture a complete receive bank at the requested absolute time. */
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

/* Keep capture opportunities on the original frame grid after processing delays. */
static uint64_t next_at(uint64_t origin, unsigned period)
{
    uint64_t limit = sdr_cycles64() + 2 * ms;
    if (origin >= limit) return origin;
    return origin + ((limit - origin + period - 1) / period) * period;
}

/* G format: check is metric/identity/sf/accepted; four semicolon arms are
 * metric/margin/SF0-accepted/winner-changed; frozen is normalized at the raw winner. */
static void print_g(int ab, const struct sss_global_diag *d,
                    const struct cs_ident *raw_best, const struct cs_ident *best)
{
    const struct cs_ident *raw = &d->winner[0];
    int metric_match = fabsf(raw->sss.metric - raw_best->sss.metric) < 0.00001f &&
        fabsf(raw->sss.second - raw_best->sss.second) < 0.00001f;
    int identity_match = raw->pci == raw_best->pci && raw->pss.pos == raw_best->pss.pos &&
        raw->half == raw_best->half && raw->sss.layout == raw_best->sss.layout;
    int sf_match = raw->sss.sf == raw_best->sss.sf;
    int accepted_match = d->accepted[0] == (best->sss.metric > 0 && best->sss.sf == 0);
    printf("G ab=%c check=%d/%d/%d/%d ", ab ? 'B' : 'A', metric_match,
           identity_match, sf_match, accepted_match);
    for (int arm = 0; arm < 4; arm++) {
        const struct cs_ident *w = &d->winner[arm];
        int changed = w->pci != raw->pci || w->sss.sf != raw->sss.sf ||
            w->pss.pos != raw->pss.pos || w->half != raw->half ||
            w->sss.layout != raw->sss.layout || fabsf(w->pss.cfo_hz - raw->pss.cfo_hz) > 0.01f;
        printf("%s%.5f/%.5f/%d/%d", arm ? ";" : "",
               w->sss.metric, w->sss.metric - 1.8f * w->sss.second,
               d->accepted[arm], changed);
    }
    printf(";frozen=%.5f\n", d->frozen_norm);
}
/* Select the strongest globally identified normal FDD cell from one capture. */
static void observe(const uint32_t *words, uint64_t t, int ab, bool norm, struct stats *s)
{
    struct pss_hit h;
    int n = cs_decimate(words, burst_n, 0, g_x0);
    pss_search(g_x0, n, CS_SHIFTS_WIDE, &h);
    float peak = h.cand[h.best][0].metric;
    s->bursts++;
    s->raw_total++;
    s->phase[ab].pss += peak >= CS_PSS_MIN;
    s->peak = fmaxf(s->peak, peak);
    if (peak < CS_PSS_MIN) { s->raw_absent++; return; }
    int m = cs_decimate(words, burst_n, CS_DEC / 2, g_x1);
    s->pss++;
    struct cs_ident best = {0};
    struct cs_ident raw_best = {0};
    int valid_sf0 = 0;
    int any_single = 0;
    for (int r = 0; r < 3; r++) {
        struct cs_ident id = {0};
        if (h.cand[r][0].metric < CS_PSS_MIN) continue;
        int ok = cs_identify(g_x0, n, g_x1, m, h.cand[r], &id);
        s->secondary = fmaxf(s->secondary, id.sss.metric);
        if (id.sss.metric > raw_best.sss.metric) raw_best = id;
        bool complete_sf0 = ok == 2 && id.sss.layout == CS_FDD_NORMAL && id.sss.sf == 0 &&
            id.pss.metric >= CS_PSS_MIN && id.sss.metric >= CS_SSS_MIN &&
            id.sss.metric >= 1.8f * id.sss.second && fabsf(id.pss.cfo_hz) <= 50000;
        valid_sf0 += complete_sf0;
        if (ok == 2 && id.sss.layout == CS_FDD_NORMAL && id.pss.metric >= CS_PSS_MIN &&
            fabsf(id.pss.cfo_hz) <= 50000 && id.sss.metric > best.sss.metric) best = id;
        for (int c = 0; c < CS_PSS_CANDS && h.cand[r][c].metric > 0; c++) {
            struct pss_cand one[CS_PSS_CANDS] = {0};
            struct cs_ident candidate = {0};
            one[0] = h.cand[r][c];
            int single_ok = cs_identify(g_x0, n, g_x1, m, one, &candidate);
            bool is_sf0 = single_ok == 2 && candidate.sss.layout == CS_FDD_NORMAL &&
                candidate.sss.sf == 0 && candidate.pss.metric >= CS_PSS_MIN &&
                candidate.sss.metric >= CS_SSS_MIN &&
                candidate.sss.metric >= 1.8f * candidate.sss.second &&
                fabsf(candidate.pss.cfo_hz) <= 50000;
            any_single |= is_sf0;
        }
    }
    struct sss_global_diag global_diag;
    sss_global_detect(g_x0, n, g_x1, m, &h, &global_diag);
    print_g(ab, &global_diag, &raw_best, &best);
    s->phase[ab].any_single += any_single;
    s->phase[ab].lost_single += any_single && !valid_sf0;
    s->phase[ab].sf0_bursts += valid_sf0 > 0;
    s->phase[ab].accepted += best.sss.metric > 0 && best.sss.sf == 0;
    s->sf0_candidates += valid_sf0;
    s->sf0_bursts += valid_sf0 > 0;
    if (valid_sf0 && best.sss.metric && best.sss.sf != 0) s->sf0_lost_global++;
    if (!raw_best.sss.metric) s->raw_absent++;
    else {
        s->raw_sss_low += raw_best.sss.metric < CS_SSS_MIN;
        s->raw_ratio_low += raw_best.sss.metric < 1.8f * raw_best.sss.second;
        s->raw_layout_bad += raw_best.sss.layout != CS_FDD_NORMAL;
        s->raw_cfo_bad += fabsf(raw_best.pss.cfo_hz) > 50000;
        s->raw_pss_bad += raw_best.pss.metric < CS_PSS_MIN;
        s->raw_sf_bad += raw_best.sss.sf != 0;
    }
    s->sss += best.sss.metric > 0 && best.sss.sf == 0;
    if (norm) {
        if (!global_diag.accepted[1]) return;
        best = global_diag.selected[1];
        s->norm_matches++;
    }
    if (!best.sss.metric || best.sss.sf != 0) return;
    int i = 0;
    while (i < s->used && s->groups[i].pci != best.pci) i++;
    if (i == s->used) s->groups[s->used++].pci = best.pci;
    struct group *g = &s->groups[i];
    g->sum += best.pss.cfo_hz;
    int raw = (best.half ? CS_DEC / 2 : 0) + CS_DEC * best.pss.pos + CS_DEC - 1;
    g->origin = t + (uint64_t)raw * (us / 16) - 104000U - best.sss.sf * ms;
    g->count++;
    if (g->count >= s->groups[s->best].count) s->best = i;
}

/* Verify the selected PCI with two passive captures per 10 ms period. */
static void real_cell(struct stats *s, const struct group *g, float cfo)
{
    for (int k = 0; k < 2; k++) {
        uint64_t at = next_at(g->origin + 104000U - 150 * us + (uint64_t)k * frame_cycles, frame_cycles), t;
        struct esp_sdr_rx_burst b;
        if (!capture(s, at, true, &b, &t)) continue;
        s->probes++;
        int n = cs_decimate_by(b.words, burst_n, 40, 0, g_x0);
        float peak = cs_pss_peak(g_x0, n, g->pci % 3, cfo);
        s->pss_peak = fmaxf(s->pss_peak, peak);
        s->hits += peak >= 0.25f;
    }
}

/* Run one SF0 MIB branch with its own CFO reset and consecutive confirmation history. */
static void decode_branch(struct stats *s, struct mib_branch *br, int branch,
                          const uint32_t *words, uint64_t at, uint64_t t,
                          uint64_t origin, uint64_t anchor, uint64_t anchor_frame, float cfo)
{
    int64_t offset = (int64_t)at - (int64_t)t;
    if (at < origin) { br->streak = 0; br->reject++; return; }
    uint64_t frame = (at - origin) / frame_cycles;
    int start;
    if (branch == 0) start = (int)lround((double)(offset - 2100) * 0.064);
    else if (branch == 1) start = (int)lround((double)offset * 0.064);
    else {
        int64_t predicted = (int64_t)anchor + (int64_t)(frame - anchor_frame) * frame_cycles;
        start = (int)lround((double)(predicted - (int64_t)t) * 0.064);
    }
    if (start < 0 || start > 40 * 16) { br->streak = 0; br->reject++; return; }
    float branch_cfo = cfo;
    esp_sdr_dl_set_cfo(branch_cfo);
    bool locked = false;
    int cp = esp_sdr_dl_refine_cp_status(words, burst_n, start, 224, false, &locked);
    br->cp_locked += locked;
    if (cp < 0 || cp > 640) { br->streak = 0; br->reject++; return; }
    int decoded_start = cp;
    esp_sdr_dl_set_cfo(branch_cfo);
    struct observation current = {.frame = frame};
    int result = esp_sdr_mib_decode(words, burst_n, decoded_start, &current.mib);
    br->count++;
    if (result < 0) { br->streak = 0; br->errors++; failure(s, result); return; }
    if (result != 1) { br->streak = 0; return; }
    br->crc++;
    if (!usable(&current.mib)) { br->errors++; failure(s, -EBADMSG); br->streak = 0; return; }
    br->valid++;
    if (br->samples > 0) {
        const struct observation *prev = &br->seen[br->samples - 1];
        unsigned frame_delta = current.frame - prev->frame;
        /* A one-frame displacement must fail the same confirmation rule. */
        struct observation shifted = current;
        shifted.frame++;
        br->negative += coherent(prev, &shifted);
        if (coherent(prev, &current)) {
            br->coherent++;
            br->streak = frame_delta == 1 ? br->streak + 1 : 1;
            br->delta_one += frame_delta == 1;
            br->interblock += (unsigned)(prev->mib.sfn % 4) + frame_delta >= 4;
            if (current.mib.sfn < prev->mib.sfn) br->wraps++;
            br->confirmed = 1;
            br->nprb = current.mib.nprb;
            br->ports = current.mib.ports;
        } else br->streak = 1;
    } else br->streak = 1;
    if (br->streak > br->max_streak) br->max_streak = br->streak;
    br->seen[br->samples++] = current;
}

/* Sample twelve phases every 0.85 ms, then run sixteen fixed SF0 opportunities. */
static void receive(long khz, int rounds, bool norm, bool fast)
{
    int64_t begin = esp_timer_get_time();
    long mhz = (khz + 500) / 1000;
    esp_sdr_fofs_khz = khz - mhz * 1000;
    int rc = esp_sdr_set_freq(mhz);
    if (rc) { printf("ERR tune=%d\n", rc); return; }
    sdr_sleep_ms(2);
    struct stats s = {0};
    uint64_t base = sdr_cycles64();
    uint64_t previous_slot = 0;
    bool have_slot = false;
    /* Alternate complete A/B rounds while keeping every capture on the 10 ms grid. */
    for (int k = 0; k < rounds * phases; k++) {
        uint64_t iteration_start = sdr_cycles64();
        int ab = (k / phases) & 1;
        uint64_t phase_offset = (uint64_t)(k % phases) * 17U * ms / 20U;
        if (ab) phase_offset += 17U * ms / 40U;
        uint64_t at = next_at(base + phase_offset, frame_cycles), t;
        uint64_t slot = (at - base) / frame_cycles;
        if (have_slot && slot > previous_slot + 1)
            s.phase[ab].skips += (int)(slot - previous_slot - 1);
        if (!have_slot || slot > previous_slot) previous_slot = slot;
        have_slot = true;
        struct esp_sdr_rx_burst b;
        if (!capture(&s, at, false, &b, &t)) {
            s.phase[ab].failures++;
            s.phase[ab].duration_ms += (sdr_cycles64() - iteration_start) / ms;
            continue;
        }
        struct phase_stats *p = &s.phase[ab];
        p->captures++;
        observe(b.words, t, ab, norm || fast, &s);
        p->duration_ms += (sdr_cycles64() - iteration_start) / ms;
        if (fast && s.used > 0) break;
    }
    int64_t acquisition_ms = (esp_timer_get_time() - begin) / 1000;
    struct group g = s.groups[s.best];
    float cfo = g.count ? g.sum / g.count : 0;
    struct mib_branch branches[3] = {0};
    int64_t mib_begin = 0;
    int64_t mib_ms = 0, real_cell_ms = 0;
    int first_age_ms = -1, last_age_ms = -1;
    if (g.count) {
        if (!fast) {
            int64_t real_begin = esp_timer_get_time();
            real_cell(&s, &g, cfo);
            real_cell_ms = (esp_timer_get_time() - real_begin) / 1000;
        }
        mib_begin = esp_timer_get_time();
        int32_t saved = esp_sdr_get_freq_corr_ppb();
        int32_t correction = lroundf(cfo * 1e6f / khz);
        float residual_cfo = cfo - correction * 1e-6f * khz;
        rc = esp_sdr_set_freq_corr_ppb(saved - correction);
        if (rc) failure(&s, rc);
        else {
            sdr_sleep_ms(2);
            esp_sdr_dl_set_pci(g.pci);
            uint64_t anchor = g.origin;
            uint64_t anchor_frame = 0, last_frame = 0;
            for (int k = 0; k < opportunities; k++) {
                uint64_t at = next_at(g.origin, frame_cycles), t;
                struct esp_sdr_rx_burst b;
                uint64_t frame_index = (at - g.origin) / frame_cycles;
                int age_ms = (int)((at - g.origin) / ms);
                if (first_age_ms < 0) first_age_ms = age_ms;
                last_age_ms = age_ms;
                if (k) s.skipped += frame_index - last_frame - 1;
                last_frame = frame_index;
                if (!capture(&s, at - 20 * us, false, &b, &t)) {
                    for (int j = 0; j < 3; j++) branches[j].streak = 0;
                    continue;
                }
                s.attempts++;
                int prev_interblock[3] = {branches[0].interblock, branches[1].interblock,
                                          branches[2].interblock};
                for (int branch = 0; branch < 3; branch++)
                    decode_branch(&s, &branches[branch], branch, b.words, at, t,
                                  g.origin, anchor, anchor_frame, residual_cfo);
                if (fast && k != opportunities - 1) continue;
                int global_start = 0;

                struct pss_hit h;
                int n = cs_decimate(b.words, burst_n, 0, g_x0);
                pss_search(g_x0, n, CS_SHIFTS_WIDE, &h);
                s.pss_tries++;
                s.pss_peak = fmaxf(s.pss_peak, h.cand[h.best][0].metric);

                if (h.cand[h.best][0].metric >= CS_PSS_MIN) {
                    int m = cs_decimate(b.words, burst_n, CS_DEC / 2, g_x1);
                    struct cs_ident id = {0};
                    if (norm) {
                        struct sss_global_diag gd;
                        sss_global_detect(g_x0, n, g_x1, m, &h, &gd);
                        if (gd.accepted[1] && gd.selected[1].pci == g.pci &&
                            gd.selected[1].sss.layout == CS_FDD_NORMAL && gd.selected[1].sss.sf == 0)
                            id = gd.selected[1];
                    } else {
                        for (int r = 0; r < 3; r++) {
                            struct cs_ident candidate = {0};
                            if (h.cand[r][0].metric < CS_PSS_MIN) continue;
                            if (cs_identify(g_x0, n, g_x1, m, h.cand[r], &candidate) == 2 &&
                                candidate.sss.layout == CS_FDD_NORMAL && candidate.pss.metric >= CS_PSS_MIN &&
                                fabsf(candidate.pss.cfo_hz) <= 50000 && candidate.sss.metric > id.sss.metric)
                                id = candidate;
                        }
                    }
                    if (id.sss.metric && id.pci == g.pci && id.sss.sf == 0) {
                        global_start = (id.half ? CS_DEC / 2 : 0) + CS_DEC * id.pss.pos + CS_DEC - 1;
                        uint64_t measured = t + (uint64_t)global_start * (us / 16) - 104000U;
                        if (!fast) {
                            /* Score the previous estimate before incorporating this observation. */
                            uint64_t predicted = anchor + (frame_index - anchor_frame) * frame_cycles;
                            int64_t residual = (int64_t)measured - (int64_t)predicted;
                            s.pss_samples[s.pss_sample_n++] = (int)llabs(residual);
                            anchor = measured;
                            anchor_frame = frame_index;
                        }
                        s.pss_hits++;
                    }
                }
                if (!fast && s.pss_hits > 0)
                    for (int branch = 0; branch < 3; branch++)
                        branches[branch].tracked_interblock += branches[branch].interblock - prev_interblock[branch];
            }
        }
        esp_sdr_dl_set_cfo(0);
        esp_sdr_dl_set_pci(0);
        rc = esp_sdr_set_freq_corr_ppb(saved);
        if (rc) failure(&s, rc);
        mib_ms = (esp_timer_get_time() - mib_begin) / 1000;
        if (fast && !rc) {
            int64_t real_begin = esp_timer_get_time();
            real_cell(&s, &g, cfo);
            real_cell_ms = (esp_timer_get_time() - real_begin) / 1000;
        }
    }
    for (int i = 0; i < s.pss_sample_n; i++)
        for (int j = i + 1; j < s.pss_sample_n; j++)
            if (s.pss_samples[j] < s.pss_samples[i]) {
                int v = s.pss_samples[i]; s.pss_samples[i] = s.pss_samples[j]; s.pss_samples[j] = v;
            }
    float p95 = fast ? -1 : s.pss_sample_n ? s.pss_samples[(s.pss_sample_n * 95 + 99) / 100 - 1] * 0.064f : -1;
    printf("MIB bursts=%d pss=%d sss=%d matches=%d pss_max=%.4f sss_max=%.4f cfo_hz=%.0f "
           "real_cell=%s probes40=%d hits40=%d attempts=%d pss_tries=%d pss_hits=%d "
           "branch_fixed=%d/%d/%d branch_nodec=%d/%d/%d branch_track=%d/%d/%d "
           "coherent=%d/%d/%d wrap=%d/%d/%d delta1=%d/%d/%d interblock=%d/%d/%d streak=%d/%d/%d "
           "cp_locked=%d/%d/%d reject=%d/%d/%d mib_nprb=%d/%d/%d mib_ports=%d/%d/%d "
           "negative=%d/%d/%d tracked_interblock=%d/%d/%d skipped=%d branch_errors=%d/%d/%d p95_samples=%.4f "
           "norm=%d fast=%d norm_matches=%d age_first_ms=%d age_last_ms=%d fast_skipped_prev=%d "
           "acq_ms=%lld mib_ms=%lld real_cell_ms=%lld "
           "sf0_valid_bursts=%d sf0_candidates=%d sf0_lost_global=%d raw_total=%d "
           "raw_absent=%d raw_sss_low=%d raw_ratio_low=%d raw_layout=%d raw_cfo=%d raw_pss=%d raw_sf=%d "
           "A=%d/%d/%d/%d/%d/%d/%d/%llu/%d B=%d/%d/%d/%d/%d/%d/%d/%llu/%d "
           "errors=%d last_error=%d elapsed_ms=%lld stack=%u\n",
           s.bursts, s.pss, s.sss, g.count, s.peak, s.secondary, cfo,
           !g.count ? "skip" : s.hits ? "pass" : "miss", s.probes, s.hits, s.attempts,
           s.pss_tries, s.pss_hits,
           branches[0].crc, branches[0].valid, branches[0].confirmed,
           branches[1].crc, branches[1].valid, branches[1].confirmed,
           branches[2].crc, branches[2].valid, branches[2].confirmed,
           branches[0].coherent, branches[1].coherent, branches[2].coherent,
           branches[0].wraps, branches[1].wraps, branches[2].wraps,
           branches[0].delta_one, branches[1].delta_one, branches[2].delta_one,
           branches[0].interblock, branches[1].interblock, branches[2].interblock,
           branches[0].max_streak, branches[1].max_streak, branches[2].max_streak,
           branches[0].cp_locked, branches[1].cp_locked, branches[2].cp_locked,
           branches[0].reject, branches[1].reject, branches[2].reject,
           branches[0].nprb, branches[1].nprb, branches[2].nprb,
           branches[0].ports, branches[1].ports, branches[2].ports,
           branches[0].negative, branches[1].negative, branches[2].negative,
           branches[0].tracked_interblock, branches[1].tracked_interblock,
           branches[2].tracked_interblock, s.skipped,
           branches[0].errors, branches[1].errors, branches[2].errors, p95,
           norm, fast, s.norm_matches, first_age_ms, last_age_ms,
           first_age_ms < 0 ? -1 : first_age_ms / 10,
           (long long)acquisition_ms, (long long)mib_ms, (long long)real_cell_ms,
           s.sf0_bursts, s.sf0_candidates, s.sf0_lost_global, s.raw_total,
           s.raw_absent, s.raw_sss_low, s.raw_ratio_low, s.raw_layout_bad,
           s.raw_cfo_bad, s.raw_pss_bad, s.raw_sf_bad,
           s.phase[0].captures, s.phase[0].failures, s.phase[0].pss,
           s.phase[0].any_single, s.phase[0].lost_single, s.phase[0].sf0_bursts,
           s.phase[0].accepted, (unsigned long long)s.phase[0].duration_ms, s.phase[0].skips,
           s.phase[1].captures, s.phase[1].failures, s.phase[1].pss,
           s.phase[1].any_single, s.phase[1].lost_single, s.phase[1].sf0_bursts,
           s.phase[1].accepted, (unsigned long long)s.phase[1].duration_ms, s.phase[1].skips,
           s.errors, s.last_error, (long long)((esp_timer_get_time() - begin) / 1000),
           (unsigned)uxTaskGetStackHighWaterMark(NULL));
}

/* Validate the UART command before tuning or receiving. */
static void command(char *line)
{
    char *tail;
    bool norm;
    bool fast = false;
    int prefix;
    if (!strncmp(line, "mib ", 4)) { norm = false; prefix = 4; }
    else if (!strncmp(line, "norm ", 5)) { norm = true; prefix = 5; }
    else if (!strncmp(line, "fast ", 5)) { norm = true; fast = true; prefix = 5; }
    else { puts("ERR command"); return; }
    long khz = strtol(line + prefix, &tail, 10);
    if (*tail != ' ' || khz < 1840000 || khz > 2780000) { puts("ERR frequency"); return; }
    long rounds = strtol(tail, &tail, 10);
    if (*tail || rounds < 1 || rounds > max_rounds) { puts("ERR rounds"); return; }
    receive(khz, rounds, norm, fast);
}

/* Initialize the passive receiver and process complete UART lines. */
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
