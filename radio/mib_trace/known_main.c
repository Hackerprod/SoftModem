/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Banco PBCH sintetico sin inicializacion de radio ni captura. */
#include <stdint.h>
#include <stdio.h>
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

#define KNOWN_COUNT(a) ((int)(sizeof(a) / sizeof((a)[0])))
static const int offsets[] = {0, 1, -1, 8, -8};
static const char *const modes[] = {"exact", "zero", "half", "inverted"};
enum {
    start = known_pad * 24 / 25,
    rows = KNOWN_COUNT(cases) * KNOWN_COUNT(modes) * KNOWN_COUNT(offsets)
};
_Static_assert(known_pad * 24 == 25 * start && start == 24, "Invalid sampling grid");
_Static_assert(rows == 600, "Incomplete matrix");

/* Cada fila conserva el retorno original y todos los campos aun en caso de fallo. */
static void trial(int id, int mode, int correction, int offset)
{
    const struct known_case *c = &cases[id];
    struct esp_sdr_mib mib = {0};
    esp_sdr_dl_set_cfo((float)correction);
    int raw = esp_sdr_mib_decode(c->words, known_n, start + offset, &mib);
    esp_sdr_dl_set_cfo(0);
    const struct pbch_diag d = pbch_probe;
    printf("KNOWN id=%d ports=%d seg=%d kind=%s cfo=%d mode=%s corr=%d offset=%d "
           "raw=%d ok=%d nprb=%d phich_ext=%d phich_res=%d sfn=%d decoded_ports=%d "
           "fstd=%u port=%u deg=%u degf=%u r=%d f=%d\n",
           id, c->ports, c->seg, c->bad_crc ? "bad_crc" : "valid", c->cfo,
           modes[mode], correction, offset, raw, mib.ok, mib.nprb, mib.phich_ext,
           mib.phich_res, mib.sfn, mib.ports, d.fstd, d.port, d.deg, d.degf, d.r, d.f);
    fflush(stdout);
}

/* Un trabajador posee la arena y recorre incluso los modos iguales con CFO cero. */
static void known_worker(void *arg)
{
    (void)arg;
    int rc = pusch_arena_init();
    if (rc) {
        printf("ERR init=%d\n", rc);
        fflush(stdout);
        vTaskDelete(NULL);
        return;
    }
    esp_sdr_dl_set_pci(known_pci);
    pbch_fixed = true;
    printf("READY cases=%d rows=%d\n", KNOWN_COUNT(cases), rows);
    fflush(stdout);
    int emitted = 0;
    for (int id = 0; id < KNOWN_COUNT(cases); ++id) {
        int hz = cases[id].cfo;
        const int corrections[] = {hz, 0, hz / 2, -hz};
        _Static_assert(KNOWN_COUNT(corrections) == KNOWN_COUNT(modes), "Mode count mismatch");
        for (int mode = 0; mode < KNOWN_COUNT(modes); ++mode) {
            for (int k = 0; k < KNOWN_COUNT(offsets); ++k) {
                trial(id, mode, corrections[mode], offsets[k]);
                ++emitted;
            }
            vTaskDelay(1);
        }
    }
    pbch_fixed = false;
    esp_sdr_dl_set_pci(0);
    printf("DONE rows=%d stack_min=%u\n", emitted, (unsigned)uxTaskGetStackHighWaterMark(NULL));
    fflush(stdout);
    vTaskDelete(NULL);
}

/* Solo se prepara el sistema de tareas antes del recorrido automatico. */
void app_main(void)
{
    sdr_os_init();
    if (xTaskCreatePinnedToCore(known_worker, "known", 16384, NULL, 5, NULL, 1) != pdPASS) {
        puts("ERR task");
        fflush(stdout);
    }
}
