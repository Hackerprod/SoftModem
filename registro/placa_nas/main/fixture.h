/* Fixture inmutable: pares DOWN/REPLY y comandos ATTACH/REPLY de transcripcion.txt.
 * Solo contiene octetos de protocolo; se excluyeron todos los campos kenb.
 */
#ifndef PLACA_NAS_FIXTURE_H
#define PLACA_NAS_FIXTURE_H

#include <stddef.h>

typedef struct {
    const char *input_hex;
    const char *output_hex;
} naslab_pair_t;

static const char NASLAB_ATTACH_OUT[] = "07417108091010000000001002a02000050201d011d1";

static const naslab_pair_t NASLAB_PAIRS[] = {
    { "075201e9e13395b7c960fe9c1200095fa2e62110327b3f450c7780004de861309aff5b46",
      "07530854d63e9171c845cb" },
    { "379035ddc700075d220102a020c14f080d24bda34b365a19",
      "47eaa41cee006cfcd80673457ef184871f983f" },
    { "27f5fc49dc01678169",
      "277331c93d019f7755f9e38b2c3e87981a750f913a2db1cedd4574c72491bb" },
    { "27293b2b700209f47b1be44396c427a23acb8b01a346a3e9eb74f13d23e399753e534f49445f24fe5dd6ca1f60b97d39953be043ab11f5d7ea7293ca2dd6f66d6e43a1ec1c1762aade28ee7c21965016f20b",
      "270b3d0abd02009846380e2100" },
    { NULL, "2794cb81df0375c34f56d25164f93eda2cae82d407" },
    { "2709d221940306c978f32021fafc50fc2b03a40e7547615cc2a53df4704a8885e512b387c9c9b26f209e5ba408559ca7d2",
      "" }
};

#define NASLAB_PAIR_COUNT (sizeof(NASLAB_PAIRS) / sizeof(NASLAB_PAIRS[0]))

#endif
