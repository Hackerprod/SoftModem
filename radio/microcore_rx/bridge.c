/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include "esp_elf.h"
#include "esp_sdr/esp_sdr.h"
#include "esp_sdr/esp_sdr_rx.h"
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "sdr_os.h"

/* El escaneo conserva su implementacion original y excluye el lector UART. */
#include "rx_scan.inc"

static QueueHandle_t g_requests;
static SemaphoreHandle_t g_call_lock;
static SemaphoreHandle_t g_completed;
static bool g_registered;
static int g_result;
static struct { int khz; int rounds; int fast; } g_request;
static bool g_receiver_ready;
static int g_receiver_error;

/* Inicializa el receptor una sola vez desde la tarea propietaria del SDR. */
static int receiver_init_once(void)
{
    if (g_receiver_ready) return 0;
    if (g_receiver_error) return g_receiver_error;

    sdr_os_init();
    int rc = esp_sdr_set_freq_corr_ppb(0);
    if (!rc) rc = esp_sdr_init();
    if (!rc) rc = esp_sdr_rx_set_lpf(0);
    if (!rc) rc = esp_sdr_rx_set_gain(40);
    if (!rc) {
        g_x0 = heap_caps_malloc(4096 * sizeof(*g_x0), MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
        if (!g_x0) rc = -ENOMEM;
    }
    if (!rc) {
        g_x1 = g_x0 + 2048;
        if (pss_init()) rc = -EIO;
    }
    if (rc) {
        if (g_x0) heap_caps_free(g_x0);
        g_x0 = NULL;
        g_x1 = NULL;
        g_receiver_error = rc;
        return rc;
    }
    g_receiver_ready = true;
    return 0;
}

/* Serializa las solicitudes para que solo esta tarea controle el SDR. */
static void receiver_task(void *arg)
{
    (void)arg;
    for (;;) {
        if (xQueueReceive(g_requests, &g_request, portMAX_DELAY) != pdTRUE) continue;
        int rc = receiver_init_once();
        if (!rc) rc = receive(g_request.khz, g_request.rounds, true, g_request.fast != 0);
        g_result = rc;
        xSemaphoreGive(g_completed);
    }
}

/* Ejecuta un escaneo pasivo y espera a que termine. MicroCore mantiene el watchdog de 120 s. */
int sm_rx_v1(int khz, int rounds, int fast)
{
    if (khz < 1840000 || khz > 2780000 || rounds < 1 || rounds > 6 || (fast != 0 && fast != 1))
        return -EINVAL;
    if (!g_registered || !g_requests || !g_call_lock || !g_completed) return -ENODEV;
    if (xSemaphoreTake(g_call_lock, pdMS_TO_TICKS(120000)) != pdTRUE) return -EBUSY;
    xSemaphoreTake(g_completed, 0);
    g_request.khz = khz;
    g_request.rounds = rounds;
    g_request.fast = fast;
    int result = -EIO;
    if (xQueueSend(g_requests, &g_request, 0) == pdTRUE &&
        xSemaphoreTake(g_completed, portMAX_DELAY) == pdTRUE) result = g_result;
    else result = -ETIMEDOUT;
    xSemaphoreGive(g_call_lock);
    return result;
}

/* Publica la API del host y arranca su unica tarea de recepcion. */
void microcore_rx_init(void)
{
    static esp_elf_symbol_table_t symbols[] = {
        ESP_ELFSYM_EXPORT(sm_rx_v1),
        ESP_ELFSYM_END,
    };
    if (g_registered) return;
    g_requests = xQueueCreate(1, sizeof(g_request));
    g_call_lock = xSemaphoreCreateMutex();
    g_completed = xSemaphoreCreateBinary();
    if (!g_requests || !g_call_lock || !g_completed) return;
    if (xTaskCreatePinnedToCore(receiver_task, "microcore_rx", 24576, NULL, 5, NULL, 1) != pdPASS)
        return;
    if (esp_elf_register_symbol(symbols) == 0) g_registered = true;
}
