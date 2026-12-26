#include "nas_auth.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

/* Dos copias para una sola SIM. Sobreviven al cierre de la instancia. */
typedef struct {
    uint8_t data[2][AKA_RECORD_SIZE];
    bool present[2], fail;
    unsigned writes;
} store_t;

static int load_record(void *ctx, const uint8_t *tag, unsigned copy, uint8_t *record)
{
    store_t *s = ctx;
    (void)tag;
    if (!s->present[copy]) return 0;
    memcpy(record, s->data[copy], AKA_RECORD_SIZE);
    return 1;
}

static bool save_record(void *ctx, const uint8_t *tag, unsigned copy, const uint8_t *record)
{
    store_t *s = ctx;
    (void)tag;
    ++s->writes;
    if (s->fail) return false;
    memcpy(s->data[copy], record, AKA_RECORD_SIZE);
    s->present[copy] = true;
    return true;
}

/* Decodifica solo las constantes de ensayo. */
static void hex(uint8_t *out, const char *input, size_t size)
{
    assert(strlen(input) == size * 2);
    for (size_t i = 0; i < size; ++i) {
        unsigned value;
        assert(sscanf_s(input + 2 * i, "%2x", &value) == 1);
        out[i] = (uint8_t)value;
    }
}

/* Compara incluso cabecera, longitud y todos los bytes de la cola vacia. */
static void check(aka_sim_t *sim, const uint8_t *request, size_t size,
                  aka_result_t result, const char *expected)
{
    nas_auth_reply_t reply;
    uint8_t bytes[NAS_AUTH_MAX_REPLY] = {0};
    size_t length = strlen(expected) / 2;
    assert(length <= sizeof(bytes));
    hex(bytes, expected, length);
    memset(&reply, 0xff, sizeof(reply));
    assert(nas_auth_handle(sim, request, size, &reply) == result);
    assert(reply.length == length && !memcmp(bytes, reply.bytes, sizeof(bytes)));
}

int main(void)
{
    store_t store = {0};
    aka_storage_t storage = {load_record, save_record, &store};
    aka_sim_t sim;
    uint8_t k[16], opc[16], req[36];
    const char *ok = "075308a54211d5e3ba50bf";
    hex(k, "465b5ce8b199b49faa5f0a2ee238a6bc", sizeof(k));
    hex(opc, "cd63cb71954a9f4e48a5994e37a02baf", sizeof(opc));
    assert(aka_open(&sim, k, opc, &storage) == AKA_OK);

    /* Juego 1 sin cambios. El salto inicial requiere sincronizacion. */
    hex(req, "07520123553cbe9637a89d218ae64dae47bf351055f328b43577b9b94a9ffac354dfafb3", sizeof(req));
    check(&sim, req, sizeof(req), AKA_SYNC, "075c15300e451e8beca43bc1611f30a9efd73c");
    hex(req + 20, "aa689c64835700007ce50e867d966176", 16);
    check(&sim, req, sizeof(req), AKA_NOT_EPS, "075c1a");
    req[35] ^= 1;
    check(&sim, req, sizeof(req), AKA_MAC, "075c14");

    /* Variante con SQN 0x27, dentro de la ventana de una SIM vacia. */
    hex(req + 20, "aa689c648357b9b9618ceb2930a55745", 16);
    /* Una sola diferencia por caso sobre una solicitud valida. */
    static const struct { size_t offset; uint8_t value; } excluded[] = {
        {0, 0x17}, /* Cabecera protegida */
        {0, 0x02}, /* Discriminador distinto de EMM */
        {1, 0x53}, /* Tipo distinto de Authentication Request */
        {2, 0x11}, /* Bits de reserva no nulos */
        {2, 0x07}, /* KSI nativo sin asignar */
        {2, 0x0f}  /* KSI mapeado sin asignar */
    };
    for (size_t i = 0; i < sizeof(excluded) / sizeof(excluded[0]); ++i) {
        size_t offset = excluded[i].offset;
        uint8_t original = req[offset];
        req[offset] = excluded[i].value;
        check(&sim, req, sizeof(req), AKA_ARGUMENT, "");
        assert(store.writes == 0);
        req[offset] = original;
    }
    check(&sim, req, sizeof(req) - 1, AKA_ARGUMENT, "");
    req[19] = 15;
    check(&sim, req, sizeof(req), AKA_ARGUMENT, "");
    req[19] = 16;
    assert(store.writes == 0);
    store.fail = true;
    check(&sim, req, sizeof(req), AKA_STORAGE, "");
    assert(store.writes == 1);
    store.fail = false;
    check(&sim, req, sizeof(req), AKA_OK, ok);
    assert(store.writes == 2);
    check(&sim, req, sizeof(req), AKA_OK, ok);
    assert(store.writes == 2);
    aka_close(&sim);
    check(&sim, req, sizeof(req), AKA_ARGUMENT, "");
    assert(aka_open(&sim, k, opc, &storage) == AKA_OK);
    check(&sim, req, sizeof(req), AKA_SYNC, "075c15300e451e8beca41ccffd1df76cc04b0c");
    aka_close(&sim);

    /* Estado ilegible en ambas copias. El adaptador no debe reiniciarlo. */
    memset(store.data, 0, sizeof(store.data));
    store.present[0] = store.present[1] = true;
    assert(aka_open(&sim, k, opc, &storage) == AKA_STATE_LOST);
    check(&sim, req, sizeof(req), AKA_STATE_LOST, "");
    assert(store.writes == 2);
    aka_close(&sim);
    puts("PASS NAS EPS simple en memoria");
    return 0;
}
