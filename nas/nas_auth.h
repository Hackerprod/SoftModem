#ifndef SKYNET_NAS_AUTH_H
#define SKYNET_NAS_AUTH_H

#include "../autenticacion/aka.h"

#define NAS_AUTH_REQUEST_SIZE 36
#define NAS_AUTH_MAX_REPLY 19

typedef struct {
    uint8_t bytes[NAS_AUTH_MAX_REPLY];
    size_t length;
} nas_auth_reply_t;

/* Una solicitud EMM simple completa. Solo emitir si length es mayor que cero.
 * El llamador gestiona la conexion de la SIM y usa buffers separados. */
aka_result_t nas_auth_handle(aka_sim_t *sim, const uint8_t *request, size_t length,
                             nas_auth_reply_t *reply);

#endif
