#include "config_client.h"

#include <string.h>
#include <time.h>
#include <sys/time.h>
#include <net/if.h>

#include "esp_crt_bundle.h"
#include "esp_http_client.h"
#include "esp_log.h"
#include "esp_netif_ip_addr.h"
#include "esp_netif.h"
#include "mbedtls/sha256.h"

#define CONFIG_URL "https://example.invalid/mail/config-v1.1.xml"
#define EXPECTED_BODY_SIZE 935U

/* Revisa que la sesion siga vigente y que su interfaz este activa y tenga IP. */
static bool session_is_bound_and_usable(const config_data_session_t *session,
                                         struct ifreq *if_name)
{
    esp_netif_ip_info_t ip_info = {0};
    struct timeval now = {0};

    if (session == NULL || session->netif == NULL || session->is_valid == NULL ||
        !session->is_valid(session->context) || !esp_netif_is_netif_up(session->netif)) {
        return false;
    }
    if (esp_netif_get_ip_info(session->netif, &ip_info) != ESP_OK || ip_info.ip.addr == 0) {
        return false;
    }
    if (esp_netif_get_nr_of_ifs() != 1 ||
        esp_netif_get_netif_impl_name(session->netif, if_name->ifr_name) != ESP_OK ||
        if_name->ifr_name[0] == '\0') {
        return false;
    }
    gettimeofday(&now, NULL);
    return now.tv_sec >= 1735689600;
}

/* Acumula una respuesta limitada y comprueba longitud y SHA-256 al terminar. */
esp_err_t config_client_validate_body(const uint8_t *body, size_t size)
{
    static const uint8_t expected_hash[32] = {
        0x76, 0x4a, 0xd5, 0x04, 0x77, 0xb5, 0x7e, 0x0d,
        0x3e, 0xa0, 0xe2, 0x39, 0xce, 0x3f, 0xac, 0xd7,
        0xa0, 0x9d, 0x71, 0x0a, 0x98, 0x74, 0x8f, 0xba,
        0xa5, 0x86, 0xa4, 0x08, 0x7d, 0x82, 0x1c, 0x0c
    };
    uint8_t digest[32];

    if (body == NULL || size != EXPECTED_BODY_SIZE) {
        return ESP_ERR_INVALID_SIZE;
    }
    if (mbedtls_sha256(body, size, digest, 0) != 0) {
        return ESP_FAIL;
    }
    return memcmp(digest, expected_hash, sizeof(expected_hash)) == 0
               ? ESP_OK
               : ESP_ERR_INVALID_CRC;
}

/* Exige una sesion explicita antes de iniciar DNS o socket y liga HTTP a su interfaz. */
__attribute__((noinline)) esp_err_t config_client_fetch(
    const config_data_session_t *session, config_client_metrics_t *metrics)
{
    struct ifreq if_name = {0};
    uint8_t body[EXPECTED_BODY_SIZE + 1];
    size_t used = 0;
    esp_err_t result;
    esp_http_client_config_t config = {0};
    esp_http_client_handle_t client;

    if (metrics == NULL) {
        return ESP_ERR_INVALID_ARG;
    }
    memset(metrics, 0, sizeof(*metrics));
    metrics->http_status = -1;
    if (!session_is_bound_and_usable(session, &if_name)) {
        return ESP_ERR_INVALID_STATE;
    }

    config.url = CONFIG_URL;
    config.method = HTTP_METHOD_GET;
    config.crt_bundle_attach = esp_crt_bundle_attach;
    config.if_name = &if_name;
    config.disable_auto_redirect = true;
    config.timeout_ms = 15000;
    config.buffer_size = 1024;
    client = esp_http_client_init(&config);
    if (client == NULL) {
        return ESP_ERR_NO_MEM;
    }

    metrics->http_attempts = 1;
    result = esp_http_client_open(client, 0);
    if (result == ESP_OK) {
        int64_t content_length = esp_http_client_fetch_headers(client);
        metrics->http_status = esp_http_client_get_status_code(client);
        if (metrics->http_status != 200 || content_length < 0 ||
            content_length > (int64_t)EXPECTED_BODY_SIZE) {
            result = ESP_ERR_INVALID_RESPONSE;
        } else {
            while (used < sizeof(body)) {
                if (!session_is_bound_and_usable(session, &if_name)) {
                    result = ESP_ERR_INVALID_STATE;
                    break;
                }
                int count = esp_http_client_read(client, (char *)body + used,
                                                 (int)(sizeof(body) - used));
                if (count < 0) {
                    result = ESP_FAIL;
                    break;
                }
                if (count == 0) {
                    break;
                }
                used += (size_t)count;
                if (used == sizeof(body)) {
                    result = ESP_ERR_INVALID_SIZE;
                }
            }
            metrics->body_bytes = used;
            if (result == ESP_OK && !esp_http_client_is_complete_data_received(client)) {
                result = ESP_ERR_INVALID_RESPONSE;
            }
            if (result == ESP_OK && !session_is_bound_and_usable(session, &if_name)) {
                result = ESP_ERR_INVALID_STATE;
            }
            if (result == ESP_OK) {
                result = config_client_validate_body(body, used);
            }
        }
    }
    esp_http_client_close(client);
    esp_http_client_cleanup(client);
    return result;
}
