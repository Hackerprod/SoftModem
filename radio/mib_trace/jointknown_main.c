/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Prueba conjunta con sincronizacion sintetica sin radio. */
#include <stdint.h>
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
    total_cases = sizeof(cases) / sizeof(cases[0]), rows = 4 * total_cases
};
_Static_assert(known_pad == 25 && exact_start == 24 && rows == 120, "Unexpected matrix");
_Static_assert(2 * ((burst_n + CS_DEC - 1) / CS_DEC) <= 2048, "Decimation capacity");
static float *g_x0, *g_x1;
struct trace {
    int stage, peak_start, measured_mhz;
};
#include "find_known.inc"

/* El bit bajo selecciona frecuencia medida y el alto tiempo medido. */
static void trial(int id, int branch, const struct trace *r, float measured)
{
    const struct known_case *c = &cases[id];
    int tried = !branch || (r->stage == 4 && r->peak_start >= 0 && r->peak_start <= 640);
    int start = INT_MIN, corr_mhz = INT_MIN, raw = INT_MIN;
    struct esp_sdr_mib mib = {0};
    struct pbch_diag d = pbch_empty();
    if (tried) {
        start = (branch & 2) ? r->peak_start : exact_start;
        corr_mhz = (branch & 1) ? r->measured_mhz : c->cfo * 1000;
        /* El redondeo a milihercios solo se utiliza en la salida. */
        esp_sdr_dl_set_cfo((branch & 1) ? measured : (float)c->cfo);
        raw = esp_sdr_mib_decode(c->words, known_n, start, &mib);
        esp_sdr_dl_set_cfo(0);
        d = pbch_probe;
    }
    printf("JOINT id=%d ports=%d seg=%d kind=%s cfo=%d branch=%d stage=%d peak_start=%d "
           "measured_mhz=%d tried=%d start=%d corr_mhz=%d raw=%d ok=%d nprb=%d "
           "phich_ext=%d phich_res=%d sfn=%d decoded_ports=%d fstd=%u port=%u deg=%u degf=%u r=%d f=%d\n",
           id, c->ports, c->seg, c->bad_crc ? "bad_crc" : "valid", c->cfo, branch,
           r->stage, r->peak_start, r->measured_mhz, tried, start, corr_mhz, raw,
           mib.ok, mib.nprb, mib.phich_ext, mib.phich_res, mib.sfn, mib.ports,
           d.fstd, d.port, d.deg, d.degf, d.r, d.f);
    fflush(stdout);
}

/* Una sola medida por bloque alimenta las cuatro ramas. */
static void joint_worker(void *arg)
{
    (void)arg;
    int rc = pusch_arena_init();
    if (!rc) {
        g_x0 = malloc(4096 * sizeof(float));
        rc = g_x0 ? pss_init() : -ENOMEM;
    }
    if (rc) {
        printf("ERR init=%d\n", rc);
        fflush(stdout);
        free(g_x0);
        vTaskDelete(NULL);
        return;
    }
    g_x1 = g_x0 + 2048;
    esp_sdr_dl_set_pci(known_pci);
    pbch_fixed = true;
    printf("READY cases=%d rows=%d\n", total_cases, rows);
    fflush(stdout);
    int emitted = 0;
    for (int id = 0; id < total_cases; ++id) {
        struct trace r = {.peak_start = INT_MIN, .measured_mhz = INT_MIN};
        float measured = NAN;
        find_reference(cases[id].words, known_pci, 0.0f, &r, &measured);
        for (int branch = 0; branch < 4; ++branch) {
            trial(id, branch, &r, measured);
            ++emitted;
        }
        vTaskDelay(1);
    }
    pbch_fixed = false;
    esp_sdr_dl_set_pci(0);
    pss_free();
    free(g_x0);
    printf("DONE rows=%d stack_min=%u\n", emitted, (unsigned)uxTaskGetStackHighWaterMark(NULL));
    fflush(stdout);
    vTaskDelete(NULL);
}

/* Arranque automatico con un solo trabajador. */
void app_main(void)
{
    sdr_os_init();
    if (xTaskCreatePinnedToCore(joint_worker, "joint", 16384, NULL, 5, NULL, 1) != pdPASS) {
        puts("ERR task");
        fflush(stdout);
    }
}
