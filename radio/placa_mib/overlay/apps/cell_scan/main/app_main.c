/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Public synchronization and PBCH only. Observations live for one request. */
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
enum { burst_n = ESP_SDR_SAMPLES_MAX, phases = 6, max_rounds = 16,
       us = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ, ms = 1000 * us, frame_cycles = 10 * ms,
       attempts = 6 };
static float *g_x0, *g_x1;
struct group {
    int pci, count;
    float sum;
    uint64_t origin;
};
struct stats {
    int bursts, errors, last_error, pss, sss, used, best;
    int probes, passes, tries, crc, valid, confirmed, nprb, ports, precise;
    float peak, secondary, probe_peak;
    struct group groups[phases * max_rounds];
};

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
    const char *check = !g.count ? "skip" : s.passes ? "pass" : s.probes ? "miss" : "error";
    printf("MIB bursts=%d pss=%d sss=%d matches=%d pss_max=%.4f sss_max=%.4f cfo_hz=%.0f "
           "real_cell=%s probes40=%d hits40=%d peak40=%.4f attempts=%d precise=%d crc=%d "
           "valid=%d confirmed=%d nprb=%d ports=%d errors=%d last_error=%d elapsed_ms=%lld stack=%u\n",
           s.bursts, s.pss, s.sss, g.count, s.peak, s.secondary, cfo, check, s.probes, s.passes,
           s.probe_peak, s.tries, s.precise, s.crc, s.valid, s.confirmed, s.nprb, s.ports,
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
