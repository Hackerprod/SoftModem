/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Passive public synchronization only. Keep observations in RAM for one request. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include "sdr_os.h"
#include "cell_search.h"
#include <esp_sdr/esp_sdr.h>
#include <esp_sdr/esp_sdr_rx.h>

#ifdef CONFIG_ESP_PHY_CALIBRATION_AND_DATA_STORAGE
#error PHY storage must be disabled
#endif

extern int32_t esp_sdr_fofs_khz;
enum { burst_n = ESP_SDR_SAMPLES_MAX, phases = 6, max_rounds = 16 };
static float *g_x0, *g_x1;
struct group { int key, count; float sum; };
struct stats {
    int bursts, errors, pss, sss, used, best;
    float peak, secondary;
    struct group groups[phases * max_rounds];
};

/* Count at most one strong synchronization per independent capture. */
static void observe(const uint32_t *words, struct stats *s)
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
        if (ok == 2 && fabsf(id.pss.cfo_hz) <= 50000 && id.sss.metric > best.sss.metric)
            best = id;
    }
    if (!best.sss.metric) return;
    s->sss++;
    int key = 4 * best.pci + best.sss.layout;
    int i = 0;
    while (i < s->used && s->groups[i].key != key) i++;
    if (i == s->used) s->groups[s->used++].key = key;
    s->groups[i].sum += best.pss.cfo_hz;
    s->groups[i].count++;
    if (s->groups[i].count > s->groups[s->best].count) s->best = i;
}

/* Cover the five millisecond period in six phases. Never export raw samples. */
static void receive(long khz, int rounds)
{
    long mhz = (khz + 500) / 1000;
    esp_sdr_fofs_khz = khz - mhz * 1000;
    if (esp_sdr_set_freq(mhz)) { puts("ERR tune"); return; }
    sdr_sleep_ms(2);
    struct stats s = {0};
    const uint32_t ms = CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ * 1000;
    uint64_t base = sdr_cycles64();
    for (int k = 0; k < rounds * phases; k++) {
        uint64_t at = base + (k % phases) * 17U * ms / 20U;
        uint64_t now = sdr_cycles64();
        while (at < now + 2U * ms) at += 5U * ms;
        sdr_sleep_us((at - now) / CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ - 1000);
        struct esp_sdr_rx_burst b;
        uint64_t t;
        if (esp_sdr_rx_capture_at(ESP_SDR_RATE_16MSPS, burst_n, &b, at, 3000, &t) || b.count != burst_n)
            s.errors++;
        else observe(b.words, &s);
    }
    struct group g = s.groups[s.best];
    printf("RX bursts=%d errors=%d pss=%d sss=%d matches=%d pss_max=%.4f sss_max=%.4f cfo_hz=%.0f",
           s.bursts, s.errors, s.pss, s.sss, g.count, s.peak, s.secondary, g.count ? g.sum/g.count : 0);
}

/* Exercise both frame halves and reject noise without touching the antenna. */
static void selftest(void)
{
    uint32_t *w = esp_sdr_rx_burst_words(), seed = 7;
    /* Probe both ends of the reserved capture bank before synthesis. */
    const int64_t started = esp_timer_get_time();
    printf("PROGRESS case=0 stage=bank bytes=%u stack=%u\n",
           (unsigned)(burst_n * sizeof(*w)), (unsigned)uxTaskGetStackHighWaterMark(NULL));
    fflush(stdout);
    volatile uint32_t *probe = w;
    probe[0] = 0x55555;
    probe[burst_n - 1] = 0xaaaaa;
    if (probe[0] != 0x55555 || probe[burst_n - 1] != 0xaaaaa) {
        printf("ERR bank");
        return;
    }
    const float offsets[] = {-45000, -12300, 0, 17400, 45000};
    int wrong = 0, phantoms = 0;
    for (int i = 0; i < 40; i++) {
        /* Separate generation time from search time and expose the low water mark. */
        printf("PROGRESS case=%d stage=synth elapsed_ms=%lld stack=%u\n", i + 1,
               (long long)((esp_timer_get_time() - started) / 1000),
               (unsigned)uxTaskGetStackHighWaterMark(NULL));
        fflush(stdout);
        int64_t begin = esp_timer_get_time();
        int pci = (int)((seed = seed * 1664525U + 1013904223U) >> 8) % 504;
        int at = 2000 + (int)((seed = seed * 1664525U + 1013904223U) >> 8) % 13000;
        int sf = i % 2 ? 5 : 0;
        float cfo = offsets[i % 5];
        float noise = 150.0f / sqrtf(2.0f) * powf(10.0f, (i < 15 ? -10 : 3) / 20.0f);
        if (i < 30) cs_synth_words(w, burst_n, at, pci, sf, cfo, 150, noise, &seed);
        else cs_synth_words(w, burst_n, 0, 0, 0, 0, 0, 80, &seed);
        int64_t generated = esp_timer_get_time();
        if (!i) {
            printf("PROGRESS case=1 stage=search synth_ms=%lld\n",
                   (long long)((generated - begin) / 1000));
            fflush(stdout);
        }
        struct pss_hit h;
        struct cs_ident id;
        int n = cs_decimate(w, burst_n, 0, g_x0);
        int m = cs_decimate(w, burst_n, CS_DEC / 2, g_x1);
        pss_search(g_x0, n, CS_SHIFTS_WIDE, &h);
        int ok = cs_identify(g_x0, n, g_x1, m, h.cand[h.best], &id);
        if (i >= 30) phantoms += ok != 0;
        else wrong += !ok || id.pci != pci || id.sss.sf != sf || fabsf(id.pss.cfo_hz - cfo) >= 1500;
        printf("PROGRESS case=%d stage=done synth_ms=%lld search_ms=%lld stack=%u wrong=%d phantoms=%d\n",
               i + 1, (long long)((generated - begin) / 1000),
               (long long)((esp_timer_get_time() - generated) / 1000),
               (unsigned)uxTaskGetStackHighWaterMark(NULL), wrong, phantoms);
        fflush(stdout);
        vTaskDelay(1);
    }
    printf("SELFTEST cases=30 wrong=%d phantoms=%d", wrong, phantoms);
}

/* Report volatile state after each request. */
static void status(void)
{
    printf(" heap=%u ppb=%ld\n", (unsigned)heap_caps_get_free_size(MALLOC_CAP_8BIT),
           (long)esp_sdr_get_freq_corr_ppb());
    fflush(stdout);
}

/* Accept only one explicit frequency and a bounded burst budget. */
static void command(char *line)
{
    if (!strcmp(line, "selftest")) selftest();
    else if (!strcmp(line, "status")) printf("READY");
    else {
        char *tail;
        if (strncmp(line, "rx ", 3)) { puts("ERR command"); return; }
        long khz = strtol(line + 3, &tail, 10);
        if (*tail != ' ' || khz < 1840000 || khz > 2780000) { puts("ERR frequency"); return; }
        long rounds = strtol(tail, &tail, 10);
        if (*tail || rounds < 1 || rounds > max_rounds) { puts("ERR rounds"); return; }
        receive(khz, rounds);
    }
    status();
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
        printf("ERR init=%d", rc ? rc : -ENOMEM);
        status();
        vTaskDelete(NULL);
        return;
    }
    g_x1 = g_x0 + 2048;
    printf("READY");
    status();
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

