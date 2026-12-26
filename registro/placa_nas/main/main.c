#include "fixture.h"
#include "nas_ue.h"
#ifdef PLACA_IP
#include "ip_lab.h"
#endif

#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

#include <stdio.h>
#include <string.h>

typedef struct {
    uint8_t copies[2][AKA_RECORD_SIZE];
    bool present[2];
} lab_storage_t;

typedef struct {
    unsigned phases;
    unsigned checks;
    unsigned failures;
} lab_result_t;

static lab_storage_t storage;
static aka_sim_t sim;
static nas_ue_t ue;

/* Convierte hex minusculo de la fixture sin exponer bytes por UART. */
static size_t parse_hex(const char *hex, uint8_t *out, size_t capacity)
{
    size_t length = 0;
    if (!hex) return 0;
    while (*hex) {
        unsigned value = 0;
        for (unsigned i = 0; i < 2; ++i) {
            const char c = hex[i];
            if (c >= '0' && c <= '9') value = value * 16u + (unsigned)(c - '0');
            else if (c >= 'a' && c <= 'f') value = value * 16u + (unsigned)(c - 'a') + 10u;
            else return SIZE_MAX;
        }
        if (length >= capacity) return SIZE_MAX;
        out[length++] = (uint8_t)value;
        hex += 2;
    }
    return length;
}

/* Compara una respuesta generada con los octetos exactos de la fixture. */
static bool matches_fixture(const uint8_t *actual, size_t actual_length, const char *expected_hex)
{
    uint8_t expected[NAS_UE_MAX_REPLY];
    const size_t expected_length = parse_hex(expected_hex, expected, sizeof(expected));
    return expected_length != SIZE_MAX && expected_length == actual_length &&
           memcmp(actual, expected, actual_length) == 0;
}

/* Guarda en RAM volatil las copias de contador AKA de esta prueba. */
static int storage_read(void *arg, const uint8_t tag[AKA_TAG_SIZE], unsigned copy,
                        uint8_t record[AKA_RECORD_SIZE])
{
    lab_storage_t *mem = arg;
    (void)tag;
    if (copy > 1 || !mem->present[copy]) return 0;
    memcpy(record, mem->copies[copy], AKA_RECORD_SIZE);
    return 1;
}

/* Mantiene en RAM las escrituras AKA; no usa NVS ni almacenamiento persistente. */
static bool storage_write(void *arg, const uint8_t tag[AKA_TAG_SIZE], unsigned copy,
                          const uint8_t record[AKA_RECORD_SIZE])
{
    lab_storage_t *mem = arg;
    (void)tag;
    if (copy > 1) return false;
    memcpy(mem->copies[copy], record, AKA_RECORD_SIZE);
    mem->present[copy] = true;
    return true;
}

/* Usa el perfil ficticio de pruebas/prueba.c para la secuencia positiva grabada. */
static bool initialize_lab(void)
{
    static const nas_ue_config_t config = {
        "001010000000001", "0010100000000101", "go.mono", { 0x00, 0xf1, 0x10 }
    };
    uint8_t k[16], opc[16];
    static const aka_storage_t callbacks = { storage_read, storage_write, &storage };
    memset(&storage, 0, sizeof(storage));
    if (parse_hex("465b5ce8b199b49faa5f0a2ee238a6bc", k, sizeof(k)) != sizeof(k)) return false;
    if (parse_hex("cd63cb71954a9f4e48a5994e37a02baf", opc, sizeof(opc)) != sizeof(opc)) return false;
    if (aka_open(&sim, k, opc, &callbacks) != AKA_OK) return false;
    return nas_ue_init(&ue, &sim, &config);
}

/* Cuenta las verificaciones para la linea final de UART. */
static void check(lab_result_t *result, bool passed)
{
    result->checks++;
    if (!passed) result->failures++;
}

/* Ejecuta siete fases y valida cada salida, evento y estado observado. */
static void run_functional_case(lab_result_t *result)
{
    uint8_t out[NAS_UE_MAX_REPLY];
    uint8_t input[NAS_UE_MAX_PDU];
    size_t out_length = 0;

#ifdef PLACA_IP
    ip_lab_before(&ue);
#endif
    /* Fase 1: genera el attach inicial desde el perfil de laboratorio. */
    result->phases++;
    memset(out, 0, sizeof(out));
    out_length = nas_ue_attach(&ue, out);
    check(result, ue.state == NAS_UE_WAITING && matches_fixture(out, out_length, NASLAB_ATTACH_OUT));

    /* Fases 2-5: reproduce los cuatro pares de bajada de la transcripcion. */
    for (size_t i = 0; i < 4; ++i) {
        result->phases++;
        const size_t input_length = parse_hex(NASLAB_PAIRS[i].input_hex, input, sizeof(input));
        memset(out, 0, sizeof(out));
        out_length = 0;
        const nas_event_t event = input_length == SIZE_MAX ? NAS_LOCAL_ERROR :
            nas_ue_receive(&ue, input, input_length, out, &out_length);
        const nas_event_t expected_event = i == 3 ? NAS_ATTACHED : NAS_REPLY;
        const int expected_state = i == 3 ? NAS_UE_REGISTERED : NAS_UE_WAITING;
        check(result, input_length != SIZE_MAX && event == expected_event && ue.state == expected_state &&
                     matches_fixture(out, out_length, NASLAB_PAIRS[i].output_hex));
        if (i == 3) {
            /* Fase 5 tambien valida el resultado de registro de la portadora. */
            check(result, event == NAS_ATTACHED && ue.state == NAS_UE_REGISTERED && ue.bearer == 5 &&
                          ue.ip[0] == 10 && ue.ip[1] == 45 && ue.ip[2] == 0 && ue.ip[3] == 52 &&
                          ue.dns[0] == 8 && ue.dns[1] == 8 && ue.dns[2] == 4 && ue.dns[3] == 4 &&
                          ue.mtu == 1400);
        }
    }

#ifdef PLACA_IP
    /* Solo abre datos si las comprobaciones anteriores han pasado. */
    if (!result->failures) ip_lab_active(&ue);
#endif
    /* Fase 6: genera la baja local y valida sus octetos y el estado IDLE. */
    result->phases++;
    memset(out, 0, sizeof(out));
    out_length = nas_ue_detach(&ue, out);
    check(result, ue.state == NAS_UE_IDLE &&
                  matches_fixture(out, out_length, NASLAB_PAIRS[4].output_hex));
    /* Fase 7: la confirmacion tardia queda ignorada despues de la baja. */
    result->phases++;
    const size_t input_length = parse_hex(NASLAB_PAIRS[5].input_hex, input, sizeof(input));
    out_length = 1;
    const nas_event_t event = input_length == SIZE_MAX ? NAS_LOCAL_ERROR :
        nas_ue_receive(&ue, input, input_length, out, &out_length);
    check(result, input_length != SIZE_MAX && event == NAS_IGNORED && ue.state == NAS_UE_IDLE && out_length == 0 &&
                  matches_fixture(out, out_length, NASLAB_PAIRS[5].output_hex));
}

/* Emite una sola linea agregada sin identidades, fixture ni material de clave. */
void app_main(void)
{
    lab_result_t result = { 0, 0, 0 };
    bool initialized = initialize_lab();
    result.checks++;
    if (!initialized) result.failures++;
    if (initialized) run_functional_case(&result);
    const UBaseType_t remaining_stack_bytes = uxTaskGetStackHighWaterMark(NULL);
    const size_t minimum_heap_bytes = heap_caps_get_minimum_free_size(MALLOC_CAP_8BIT);
    const bool passed = initialized && result.failures == 0;
#ifdef PLACA_IP
    ip_lab_after(&ue, passed);
#endif
    printf("NASLAB phases=%u checks=%u failures=%u stack_min_free_bytes=%u heap_min_free_bytes=%u %s\n",
           result.phases, result.checks, result.failures, (unsigned)remaining_stack_bytes,
           (unsigned)minimum_heap_bytes, passed ? "PASS" : "FAIL");
    if (initialized) {
        nas_ue_close(&ue);
        aka_close(&sim);
    }
    vTaskSuspend(NULL);
}
