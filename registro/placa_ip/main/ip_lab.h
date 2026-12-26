#pragma once

#include "nas_ue.h"

/* Mantiene el resultado de datos separado del contador de pruebas NAS. */
void ip_lab_before(const nas_ue_t *ue);
void ip_lab_active(const nas_ue_t *ue);
void ip_lab_after(const nas_ue_t *ue, bool nas_ok);
