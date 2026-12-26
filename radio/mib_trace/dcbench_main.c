/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Control de continua sintetica sin iniciar radio ni capturar muestras. */
#include <errno.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "sdr_os.h"
#include "lte_phy_internal.h"
#include <esp_sdr/dl_decode.h>
#include "driftpb_diag.h"
#include "known.inc"

#if !CONFIG_LTE_PHY_ANY_CELL || !CONFIG_ESP_CONSOLE_UART_DEFAULT || CONFIG_ESP_CONSOLE_UART_BAUDRATE != 115200
#error Requires runtime PCI and default UART at 115200
#endif

extern const float *pbch_dc_mean;
static const int offsets[][2] = {{0, 0}, {38, 0}, {-38, 0}, {0, 38}, {0, -38}};
enum {
    start = known_pad * 24 / 25, first = 8025, end = 12600, count = end - first,
    total_cases = sizeof(cases) / sizeof(cases[0]),
    variants = sizeof(offsets) / sizeof(offsets[0]), rows = total_cases * variants
};
_Static_assert(known_pad == 25 && start == 24 && known_n == 13025 && rows == 150,
               "Unexpected DC matrix");
struct moments {
    int si, sq;
    int64_t energy;
};

/* Recuperar los dos enteros con signo del ADC de diez bits. */
static int component(uint32_t word, unsigned shift)
{
    return (int)(((word >> shift) & 1023u) ^ 512u) - 512;
}

/* Usar exactamente los cuatro simbolos para calibrar y estimar las medias. */
static struct moments measure(const uint32_t *words)
{
    struct moments m = {0};
    for (int n = first; n < end; ++n) {
        int i = component(words[n], 10), q = component(words[n], 0);
        m.si += i;
        m.sq += q;
        m.energy += i*i + q*q;
    }
    return m;
}

static double bias(struct moments m)
{
    return (double)m.si * m.si + (double)m.sq * m.sq;
}

/* Centrar solo para estimar la ganancia. El sesgo se suma tras redondear. */
static unsigned adc(int input, double gain, int offset, unsigned *sat)
{
    long v = lround(input * gain) + offset;
    if (v < -512 || v > 511) {
        ++*sat;
        v = v < 0 ? -512 : 511;
    }
    return (unsigned)v & 1023u;
}

/* Cada pareja comparte todas las muestras, el inicio y la frecuencia exactos. */
static void trial(uint32_t *words, int id, int variant, double gain)
{
    const struct known_case *c = &cases[id];
    unsigned sat = 0;
    uint32_t hash = 2166136261u;
    for (int n = 0; n < known_n; ++n) {
        unsigned i = adc(component(c->words[n], 10), gain, offsets[variant][0], &sat);
        unsigned q = adc(component(c->words[n], 0), gain, offsets[variant][1], &sat);
        words[n] = (i << 10) | q;
        hash = (hash ^ words[n]) * 16777619u;
    }
    struct moments m = measure(words);
    int dc_ppm = m.energy ? (int)lround(1e6 * bias(m) / ((double)count * m.energy)) : -1;
    const float mean[2] = {(float)m.si / count, (float)m.sq / count};
    unsigned tried = 0, raw = 0, match = 0, errors = 0, fstd = 0;
    int r4[2];
    for (int branch = 0; branch < 2; ++branch) {
        unsigned bit = 1u << branch;
        struct esp_sdr_mib mib = {0};
        tried |= bit;
        esp_sdr_dl_set_cfo((float)c->cfo);
        pbch_probe = pbch_empty();
        /* Prestar la media solo durante la segunda llamada sincrona. */
        pbch_dc_mean = branch ? mean : NULL;
        int rc = esp_sdr_mib_decode(words, known_n, start, &mib);
        pbch_dc_mean = NULL;
        esp_sdr_dl_set_cfo(0);
        r4[branch] = pbch_probe.f;
        if (pbch_probe.fstd) fstd |= bit;
        if (rc != 0 && rc != 1) errors |= bit;
        if (rc == 1) {
            raw |= bit;
            if (mib.ok == 1 && mib.nprb == 50 && mib.phich_ext == 1 && mib.phich_res == 2 &&
                mib.sfn == 548 + c->seg && mib.ports == c->ports) match |= bit;
        }
    }
    printf("DCB %d %d %u %d %u %u %u %u %u %d %d %u\n", id, variant, sat, dc_ppm,
           tried, raw, match, errors, fstd, r4[0], r4[1], (unsigned)hash);
    fflush(stdout);
}

/* Un solo trabajador posee la arena y el puntero temporal del decodificador. */
static void dc_worker(void *arg)
{
    (void)arg;
    uint32_t *words = malloc(sizeof(cases[0].words));
    int rc = words ? pusch_arena_init() : -ENOMEM;
    if (rc) {
        printf("ERR init=%d\n", rc);
        fflush(stdout);
        free(words);
        vTaskDelete(NULL);
        return;
    }
    esp_sdr_dl_set_pci(known_pci);
    pbch_fixed = false;
    pbch_dc_mean = NULL;
    printf("READY cases=%d variants=%d rows=%d\n", total_cases, variants, rows);
    fflush(stdout);
    int emitted = 0;
    for (int id = 0; id < total_cases; ++id) {
        struct moments m = measure(cases[id].words);
        double centered = (double)count * m.energy - bias(m);
        if (!(centered > 0)) {
            printf("ERR variance id=%d\n", id);
            break;
        }
        double gain = 6.0 * count / sqrt(centered);
        for (int variant = 0; variant < variants; ++variant) {
            trial(words, id, variant, gain);
            ++emitted;
            vTaskDelay(1);
        }
    }
    esp_sdr_dl_set_pci(0);
    free(words);
    printf("DONE rows=%d stack_min=%u\n", emitted, (unsigned)uxTaskGetStackHighWaterMark(NULL));
    fflush(stdout);
    vTaskDelete(NULL);
}

/* Inicio automatico sin acceso a perifericos de radio. */
void app_main(void)
{
    sdr_os_init();
    if (xTaskCreatePinnedToCore(dc_worker, "dcbench", 16384, NULL, 5, NULL, 1) != pdPASS) {
        puts("ERR task");
        fflush(stdout);
    }
}
