#include "nas_auth.h"

/* Fuerza la resolucion del adaptador y sus dependencias sin datos de SIM. */
void app_main(void)
{
    nas_auth_reply_t salida;
    (void)nas_auth_handle(NULL, NULL, 0, &salida);
}
