#include "aka_nvs.h"

#include <stdio.h>

/* 7 bytes de tag y la copia: 15 caracteres, el maximo de NVS. */
static void key_name(char key[16], const uint8_t tag[AKA_TAG_SIZE], unsigned copy)
{
	snprintf(key, 16, "%02x%02x%02x%02x%02x%02x%02x%u", tag[0], tag[1], tag[2], tag[3], tag[4], tag[5], tag[6], copy & 1u);
}

static int nvs_read(void *arg, const uint8_t tag[AKA_TAG_SIZE], unsigned copy, uint8_t record[AKA_RECORD_SIZE])
{
	char key[16];
	size_t size = AKA_RECORD_SIZE;
	key_name(key, tag, copy);
	const esp_err_t rc = nvs_get_blob(*(nvs_handle_t *)arg, key, record, &size);
	if (rc == ESP_ERR_NVS_NOT_FOUND) return 0;
	return rc == ESP_OK && size == AKA_RECORD_SIZE ? 1 : -1;
}

static bool nvs_write(void *arg, const uint8_t tag[AKA_TAG_SIZE], unsigned copy, const uint8_t record[AKA_RECORD_SIZE])
{
	char key[16];
	const nvs_handle_t handle = *(nvs_handle_t *)arg;
	key_name(key, tag, copy);
	return nvs_set_blob(handle, key, record, AKA_RECORD_SIZE) == ESP_OK && nvs_commit(handle) == ESP_OK;
}

esp_err_t aka_nvs_open(nvs_handle_t *handle, aka_storage_t *storage)
{
	const esp_err_t rc = nvs_open("skynet_sqn", NVS_READWRITE, handle);
	if (rc == ESP_OK) *storage = (aka_storage_t){ .read = nvs_read, .write = nvs_write, .arg = handle };
	return rc;
}
