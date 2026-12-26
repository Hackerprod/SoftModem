/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Prueba conjunta con sincronizacion sintetica sin radio. */
#include <stdint.h>
#include <string.h>
#include <errno.h>
#include <stdio.h>
#include <math.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "sdr_os.h"
#include "lte_phy_internal.h"
#include <esp_sdr/dl_decode.h>
#include "driftpb_diag.h"
#include "track_diag.h"
#include "known.inc"

#if !CONFIG_LTE_PHY_ANY_CELL || CONFIG_ESP_DEFAULT_CPU_FREQ_MHZ != 240 || !CONFIG_ESP_CONSOLE_UART_DEFAULT || CONFIG_ESP_CONSOLE_UART_BAUDRATE != 115200
#error Requires runtime PCI and default UART at 115200 and 240 MHz
#endif

enum {
    us = 240, burst_n = known_n, exact_start = known_pad * 24 / 25,
    total_cases = sizeof(cases) / sizeof(cases[0]), conditions = 27, rows = conditions * total_cases
};
_Static_assert(known_pad == 25 && exact_start == 24 && rows == 810 && burst_n == 13025, "Unexpected matrix");
_Static_assert(2 * ((burst_n + CS_DEC - 1) / CS_DEC) <= 2048, "Decimation capacity");
static float *g_x0, *g_x1;
struct trace {
    int stage, peak_start, measured_mhz;
};
#include "find_known.inc"

/* Una sola copia de trabajo para no alterar los vectores de control. */
static uint32_t *samples;
static const int ppm[] = {0, 5, -5, 20, -20, 200, -200};
enum factor { CLEAN, CLOCK, NOISE, TONE, DC_OFFSET, CLIP, IQ_GAIN };
struct stats {
    unsigned changed, outside, sat, clip;
    uint64_t delta2, base2;
    uint32_t hash;
};

/* Extrae componentes de diez bits con signo y extiende con ceros. */
static int component(uint32_t word, unsigned shift)
{
    return (int)(((word >> shift) & 1023u) ^ 512u) - 512;
}

static uint32_t at(const uint32_t *words, int n)
{
    return n >= 0 && n < burst_n ? words[n] : 0;
}

/* La saturacion cuenta componentes que desbordan despues del redondeo. */
static unsigned adc(float x, struct stats *s)
{
    int v = (int)lroundf(x);
    if (v < -512 || v > 511) {
        ++s->sat;
        v = v < 0 ? -512 : 511;
    }
    return (unsigned)v & 1023u;
}

/* Uniforme abierto para Box Muller, misma secuencia en cada pareja. */
static float uniform_open(uint32_t *state)
{
    uint32_t x = *state;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *state = x;
    return ((x >> 9) + 0.5f) / 8388608.0f;
}

/* La amplitud se calibra sobre las muestras activas del control valido. */
static float calibrate(int id, bool pbch, int *peak)
{
    int first = pbch ? 8025 : 5742;
    int end = pbch ? 12600 : 8025;
    uint64_t power = 0;
    *peak = 0;
    for (int n = first; n < end; ++n) {
        uint32_t w = cases[id].words[n];
        int i = component(w, 10), q = component(w, 0);
        power += i*i + q*q;
        if (abs(i) > *peak) *peak = abs(i);
        if (abs(q) > *peak) *peak = abs(q);
    }
    return sqrtf((float)power / (end - first));
}

/* El cambio de reloj es global. Los demas factores se aislan por zona. */
static float prepare(int cond, int id, struct stats *s)
{
    const struct known_case *c = &cases[id];
    int pair = id - 5 * c->bad_crc;
    bool local = cond >= 7;
    int code = local ? cond - 7 : 0;
    enum factor factor = local ? NOISE + code / 4 : (cond ? CLOCK : CLEAN);
    bool pbch = code & 1, strong = code & 2;
    int first = local ? (pbch ? 8025 : known_pad) : 0;
    int end = local ? (pbch ? burst_n : 8025) : burst_n;
    int peak = 0;
    float rms = local ? calibrate(pair, pbch, &peak) : 0;
    float limit = peak * (strong ? 0.4f : 0.8f);
    float ratio = powf(10.0f, (strong ? 3.0f : 1.0f) / 20.0f);
    float gain_q = sqrtf(2.0f / (1.0f + ratio * ratio));
    float gain_i = ratio * gain_q;
    uint32_t state = 0x9e3779b9u ^ (uint32_t)pair;
    int drift = factor == CLOCK ? ppm[cond] : 0;
    float slope = -(float)drift / (1000000 + drift);
    const float tau = 6.283185307179586f;
    memcpy(samples, c->words, sizeof(c->words));
    for (int n = first; n < end && factor != CLEAN; ++n) {
        float i = component(c->words[n], 10), q = component(c->words[n], 0);
        switch (factor) {
        case CLOCK: {
            /* Evaluar solo el desplazamiento evita perder precision al sumar n. */
            float offset = (n - known_pad) * slope;
            int step = (int)floorf(offset);
            float w = offset - step;
            uint32_t a = at(c->words, n + step), b = at(c->words, n + step + 1);
            i = component(a, 10) + w * (component(b, 10) - component(a, 10));
            q = component(a, 0) + w * (component(b, 0) - component(a, 0));
            break;
        }
        case NOISE: {
            float radius = rms * (strong ? 1.0f : 0.1f) * sqrtf(-logf(uniform_open(&state)));
            float phase = tau * uniform_open(&state);
            i += radius * cosf(phase);
            q += radius * sinf(phase);
            break;
        }
        case TONE: {
            float phase = tau * ((33 * (n - known_pad)) % 3200) / 3200.0f;
            float amplitude = rms * (strong ? 1.0f : 0.3f);
            i += amplitude * cosf(phase);
            q += amplitude * sinf(phase);
            break;
        }
        case DC_OFFSET:
            i += rms * (strong ? 1.0f : 0.1f);
            break;
        case CLIP:
            if (fabsf(i) > limit) {
                i = copysignf(limit, i);
                ++s->clip;
            }
            if (fabsf(q) > limit) {
                q = copysignf(limit, q);
                ++s->clip;
            }
            break;
        case IQ_GAIN:
            i *= gain_i;
            q *= gain_q;
            break;
        case CLEAN:
            break;
        }
        unsigned hi = adc(i, s);
        samples[n] = (hi << 10) | adc(q, s);
    }
    /* Verificar el resultado cuantizado incluyendo toda la zona protegida. */
    s->hash = 2166136261u;
    for (int n = 0; n < burst_n; ++n) {
        uint32_t a = c->words[n], b = samples[n];
        s->hash = (s->hash ^ b) * 16777619u;
        s->changed += a != b;
        if (n < first || n >= end) {
            s->outside += a != b;
            continue;
        }
        int i = component(a, 10), q = component(a, 0);
        int di = component(b, 10) - i, dq = component(b, 0) - q;
        s->base2 += i*i + q*q;
        s->delta2 += di*di + dq*dq;
    }
    return (float)(c->cfo / (1.0 + drift / 1000000.0));
}

/* Los bits de rama seleccionan frecuencia medida y tiempo medido. */
static void trial(int cond, int id)
{
    const struct known_case *c = &cases[id];
    struct stats s = {0};
    float exact = prepare(cond, id, &s), measured = NAN;
    struct trace r = {.peak_start = INT_MIN, .measured_mhz = INT_MIN};
    find_reference(samples, known_pci, 0.0f, &r, &measured);
    unsigned tried = 0, raw = 0, match = 0, errors = 0, fstd = 0;
    struct pbch_diag initial = pbch_empty(), final = pbch_empty();
    for (int branch = 0; branch < 4; ++branch) {
        if (branch && !(r.stage == 4 && r.peak_start >= 0 && r.peak_start <= 640)) continue;
        unsigned bit = 1u << branch;
        tried |= bit;
        struct esp_sdr_mib mib = {0};
        int start = (branch & 2) ? r.peak_start : exact_start;
        esp_sdr_dl_set_cfo((branch & 1) ? measured : exact);
        int rc = esp_sdr_mib_decode(samples, known_n, start, &mib);
        esp_sdr_dl_set_cfo(0);
        if (!branch) initial = pbch_probe;
        if (branch == 3) final = pbch_probe;
        if (pbch_probe.fstd) fstd |= bit;
        if (rc != 0 && rc != 1) errors |= bit;
        if (rc == 1) {
            raw |= bit;
            if (mib.ok == 1 && mib.nprb == 50 && mib.phich_ext == 1 && mib.phich_res == 2 &&
                mib.sfn == 548 + c->seg && mib.ports == c->ports) match |= bit;
        }
    }
    printf("FACT %d %d %d %d %d %u %u %u %u %u %d %d %u %u %u %u %llu %llu %u %d %d\n",
           cond, id, r.stage, r.peak_start, r.measured_mhz, tried, raw, match, errors, fstd,
           initial.r, final.r, s.changed, s.outside, s.sat, s.clip,
           (unsigned long long)s.delta2, (unsigned long long)s.base2, (unsigned)s.hash,
           initial.f, final.f);
    fflush(stdout);
}

/* Una sola medida por bloque alimenta las cuatro ramas. */
static void factors_worker(void *arg)
{
    (void)arg;
    samples = malloc(sizeof(cases[0].words));
    int rc = samples ? pusch_arena_init() : -ENOMEM;
    if (!rc) {
        g_x0 = malloc(4096 * sizeof(float));
        rc = g_x0 ? pss_init() : -ENOMEM;
    }
    if (rc) {
        printf("ERR init=%d\n", rc);
        fflush(stdout);
        free(g_x0);
        free(samples);
        vTaskDelete(NULL);
        return;
    }
    g_x1 = g_x0 + 2048;
    esp_sdr_dl_set_pci(known_pci);
    pbch_fixed = true;
    printf("READY cases=%d conditions=%d rows=%d\n", total_cases, conditions, rows);
    fflush(stdout);
    int emitted = 0;
    for (int cond = 0; cond < conditions; ++cond) {
        for (int id = 0; id < total_cases; ++id) {
            trial(cond, id);
            ++emitted;
            vTaskDelay(1);
        }
    }
    pbch_fixed = false;
    esp_sdr_dl_set_pci(0);
    pss_free();
    free(g_x0);
    free(samples);
    printf("DONE rows=%d stack_min=%u\n", emitted, (unsigned)uxTaskGetStackHighWaterMark(NULL));
    fflush(stdout);
    vTaskDelete(NULL);
}

/* Arranque automatico con un solo trabajador. */
void app_main(void)
{
    sdr_os_init();
    if (xTaskCreatePinnedToCore(factors_worker, "factors", 16384, NULL, 5, NULL, 1) != pdPASS) {
        puts("ERR task");
        fflush(stdout);
    }
}
