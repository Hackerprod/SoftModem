#ifndef CONFIG_CLIENT_H
#define CONFIG_CLIENT_H

#include <stdbool.h>
#include <stddef.h>
#include "esp_err.h"
#include "esp_netif.h"

typedef bool (*config_session_valid_fn)(void *context);

typedef struct {
    esp_netif_t *netif;
    config_session_valid_fn is_valid;
    void *context;
} config_data_session_t;

typedef struct {
    unsigned http_attempts;
    int http_status;
    size_t body_bytes;
} config_client_metrics_t;

/* Descarga y valida el documento mediante la interfaz de la sesion autorizada. */
esp_err_t config_client_fetch(const config_data_session_t *session,
                              config_client_metrics_t *metrics);

/* Valida longitud y SHA-256 del documento completo. */
esp_err_t config_client_validate_body(const uint8_t *body, size_t size);

#endif
