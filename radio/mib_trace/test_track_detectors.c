/* Host only. The staged sss.c already includes the new tracker. */
#include "sss.c"
#define diag_finite shadow_finite
#include "sss_diag.inc"
