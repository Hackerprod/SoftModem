#include "nas_ue.h"

/* Entradas vacias: solo obliga al enlazador a resolver el modulo entero. */
void app_main(void)
{
	static nas_ue_t ue;
	static uint8_t out[NAS_UE_MAX_REPLY];
	size_t length;
	if (nas_ue_init(&ue, NULL, NULL)) nas_ue_attach(&ue, out);
	(void)nas_ue_receive(&ue, NULL, 0, out, &length);
	(void)nas_ue_detach(&ue, out);
	(void)nas_ue_kenb(&ue, out);
}
