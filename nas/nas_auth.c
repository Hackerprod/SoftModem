#include "nas_auth.h"
#include <string.h>

enum {
    EMM_PLAIN = 0x07, AUTH_REQUEST = 0x52, AUTH_RESPONSE = 0x53, AUTH_FAILURE = 0x5c,
    RAND_OFFSET = 3, AUTN_OFFSET = 20, AUTS_IE = 0x30
};

/* TS 24.301: cabecera simple, KSI, RAND de 16 octetos y AUTN con longitud. */
aka_result_t nas_auth_handle(aka_sim_t *sim, const uint8_t *request, size_t length,
                             nas_auth_reply_t *reply)
{
    if (!reply) return AKA_ARGUMENT;
    memset(reply, 0, sizeof(*reply));
    if (!request || length != NAS_AUTH_REQUEST_SIZE ||
        request[0] != EMM_PLAIN || request[1] != AUTH_REQUEST ||
        (request[2] & 0xf0) || (request[2] & 7) == 7 || request[AUTN_OFFSET - 1] != 16)
        return AKA_ARGUMENT;

    aka_response_t response = {0};
    aka_result_t result = aka_authenticate(sim, request + RAND_OFFSET,
                                           request + AUTN_OFFSET, &response);
    uint8_t *p = reply->bytes;
    switch (result) {
    case AKA_OK:
        p[0] = EMM_PLAIN;
        p[1] = AUTH_RESPONSE;
        p[2] = (uint8_t)sizeof(response.res);
        memcpy(p + 3, response.res, sizeof(response.res));
        reply->length = 3 + sizeof(response.res);
        break;
    case AKA_MAC:
    case AKA_NOT_EPS:
    case AKA_SYNC:
        p[0] = EMM_PLAIN;
        p[1] = AUTH_FAILURE;
        p[2] = result == AKA_MAC ? 20 : result == AKA_SYNC ? 21 : 26;
        reply->length = 3;
        if (result == AKA_SYNC) {
            p[3] = AUTS_IE;
            p[4] = (uint8_t)sizeof(response.auts);
            memcpy(p + 5, response.auts, sizeof(response.auts));
            reply->length = 5 + sizeof(response.auts);
        }
        break;
    default:
        /* Un fallo local deja la salida vacia y el contador bajo control de AKA. */
        break;
    }

    /* CK e IK solo viven en la respuesta temporal del adaptador. */
    volatile uint8_t *tmp = (volatile uint8_t *)&response;
    for (size_t i = 0; i < sizeof(response); ++i) tmp[i] = 0;
    return result;
}
