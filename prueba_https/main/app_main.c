#include <string.h>

#include "config_client.h"
#include "esp_log.h"

#define FIXTURE_SIZE 935U

extern const uint8_t reference_xml_start[] asm("_binary_reference_xml_start");
extern const uint8_t reference_xml_end[] asm("_binary_reference_xml_end");

static const char *TAG = "soft_e2e";

/* Verifica el fixture embebido y demuestra que los bytes alterados o truncados fallan. */
static bool run_fixture_checks(unsigned *passed, unsigned *total)
{
    const size_t fixture_size = (size_t)(reference_xml_end - reference_xml_start);
    uint8_t changed[FIXTURE_SIZE];
    bool good;

    (*total)++;
    good = fixture_size == FIXTURE_SIZE &&
           config_client_validate_body(reference_xml_start, fixture_size) == ESP_OK;
    if (good) (*passed)++;

    if (fixture_size != FIXTURE_SIZE) return false;
    memcpy(changed, reference_xml_start, sizeof(changed));
    changed[0] ^= 0x01;
    (*total)++;
    if (config_client_validate_body(changed, sizeof(changed)) != ESP_OK) (*passed)++;

    (*total)++;
    if (fixture_size == FIXTURE_SIZE &&
        config_client_validate_body(reference_xml_start, fixture_size - 1) != ESP_OK) (*passed)++;
    return good;
}

/* Ejecuta solo comprobaciones locales; la descarga queda pendiente sin sesion autorizada. */
void app_main(void)
{
    unsigned passed = 0;
    unsigned total = 0;
    config_client_metrics_t metrics;
    esp_err_t fetch_result;
    bool fixture_ok = run_fixture_checks(&passed, &total);

    /* NULL verifica que no se llegue a DNS ni socket sin una sesion de datos. */
    fetch_result = config_client_fetch(NULL, &metrics);
    total++;
    if (fetch_result == ESP_ERR_INVALID_STATE && metrics.http_attempts == 0) passed++;

    ESP_LOGI(TAG, "E2E selftest=%s checks=%u/%u connection=PENDING http_attempts=%u",
             fixture_ok && passed == total ? "PASS" : "FAIL", passed, total,
             metrics.http_attempts);
}
