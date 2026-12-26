/* Almacen del contador en NVS para ESP32-S3. */
#ifndef SKYNET_AKA_NVS_H
#define SKYNET_AKA_NVS_H

#include "aka.h"
#include "esp_err.h"
#include "nvs.h"

/* nvs_flash_init debe haberse llamado antes. */
esp_err_t aka_nvs_open(nvs_handle_t *handle, aka_storage_t *storage);

#endif
