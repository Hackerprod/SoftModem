/* Dispositivo de laboratorio: el mismo codigo del modem detras de stdin y stdout.
 * Uso: cliente ARCHIVO_SQN IMSI K OPC APN PLMN_BCD. Solo claves de prueba: van en la linea de ordenes.
 * Entrada: ATTACH, DOWN hex, DETACH. Salida: una linea por orden, con todo lo que cambio. */
#include "../nas_ue.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* El contador vive en disco: matar el proceso equivale a cortar la corriente. */
static int load(void *arg, const uint8_t tag[AKA_TAG_SIZE], unsigned copy, uint8_t record[AKA_RECORD_SIZE])
{
	char path[512];
	(void)tag;
	snprintf(path, sizeof(path), "%s.%u", (const char *)arg, copy);
	FILE *f = fopen(path, "rb");
	if (!f) return 0;
	const size_t n = fread(record, 1, AKA_RECORD_SIZE, f);
	fclose(f);
	return n == AKA_RECORD_SIZE ? 1 : -1;
}

static bool store(void *arg, const uint8_t tag[AKA_TAG_SIZE], unsigned copy, const uint8_t record[AKA_RECORD_SIZE])
{
	char path[512];
	(void)tag;
	snprintf(path, sizeof(path), "%s.%u", (const char *)arg, copy);
	FILE *f = fopen(path, "wb");
	if (!f) return false;
	const bool ok = fwrite(record, 1, AKA_RECORD_SIZE, f) == AKA_RECORD_SIZE;
	return fclose(f) == 0 && ok;
}

static size_t unhex(const char *text, uint8_t *out, size_t max)
{
	size_t n = 0;
	unsigned value;
	for (; n < max && sscanf(text + 2 * n, "%2x", &value) == 1; n++) out[n] = (uint8_t)value;
	return n;
}

static void print(const char *name, const uint8_t *data, size_t length)
{
	printf(" %s=", name);
	while (length--) printf("%02x", *data++);
}

int main(int argc, char **argv)
{
	static const char *names[] = { "IGNORED", "REPLY", "ATTACHED", "DETACHED", "REJECTED", "FALSE_NETWORK", "LOCAL_ERROR" };
	static nas_ue_t ue;
	static aka_sim_t sim;
	static char line[2 * NAS_UE_MAX_PDU + 64];
	nas_ue_config_t config = { .imeisv = "0010100000000101" };
	uint8_t k[16], opc[16], out[NAS_UE_MAX_REPLY], pdu[NAS_UE_MAX_PDU + 1], kenb[32];
	if (argc != 7 || strlen(argv[2]) > 15 || strlen(argv[5]) > NAS_UE_MAX_APN || unhex(argv[3], k, 16) != 16 ||
	    unhex(argv[4], opc, 16) != 16 || unhex(argv[6], config.serving_plmn, 3) != 3) return 2;
	strcpy(config.imsi, argv[2]);
	strcpy(config.apn, argv[5]);
	const aka_storage_t storage = { load, store, argv[1] };
	if (aka_open(&sim, k, opc, &storage) != AKA_OK || !nas_ue_init(&ue, &sim, &config)) return 3;
	while (fgets(line, sizeof(line), stdin)) {
		size_t length = 0;
		const char *event = "REPLY";
		if (!strncmp(line, "ATTACH", 6)) length = nas_ue_attach(&ue, out);
		else if (!strncmp(line, "DETACH", 6)) length = nas_ue_detach(&ue, out);
		else if (!strncmp(line, "DOWN ", 5)) event = names[nas_ue_receive(&ue, pdu, unhex(line + 5, pdu, sizeof(pdu)), out, &length)];
		else return 4;
		printf("%s", event);
		if (length) print("out", out, length);
		if (ue.state == NAS_UE_REGISTERED) {
			printf(" ip=%u.%u.%u.%u dns=%u.%u.%u.%u mtu=%u bearer=%u", ue.ip[0], ue.ip[1], ue.ip[2], ue.ip[3],
			       ue.dns[0], ue.dns[1], ue.dns[2], ue.dns[3], ue.mtu, ue.bearer);
			print("guti", ue.guti, ue.has_guti ? sizeof(ue.guti) : 0);
		}
		if (nas_ue_kenb(&ue, kenb)) print("kenb", kenb, sizeof(kenb));
		printf(" cause=%u esm=%u sim=%d\n", ue.cause, ue.esm_cause, (int)ue.sim_result);
		fflush(stdout);
	}
	return 0;
}
