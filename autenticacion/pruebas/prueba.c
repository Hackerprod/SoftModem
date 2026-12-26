#include "../aka.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { printf("FALLO linea %d: %s\n", __LINE__, #x); exit(1); } } while (0)

/* Flash simulada. cut: numero de byte donde se interrumpe la siguiente escritura; -1 sin corte. */
typedef struct {
	uint8_t tag[4][AKA_TAG_SIZE], data[4][2][AKA_RECORD_SIZE];
	bool used[4], present[4][2], refuse, silent, read_error;
	int cut, writes;
} flash_t;

static int find(flash_t *f, const uint8_t *tag, bool add)
{
	for (int i = 0; i < 4; i++) if (f->used[i] && !memcmp(f->tag[i], tag, AKA_TAG_SIZE)) return i;
	for (int i = 0; add && i < 4; i++) if (!f->used[i]) {
		f->used[i] = true;
		memcpy(f->tag[i], tag, AKA_TAG_SIZE);
		return i;
	}
	return -1;
}

static int read_flash(void *arg, const uint8_t *tag, unsigned copy, uint8_t *out)
{
	flash_t *f = arg;
	const int i = find(f, tag, false);
	if (f->read_error) return -1;
	if (i < 0 || !f->present[i][copy]) return 0;
	memcpy(out, f->data[i][copy], AKA_RECORD_SIZE);
	return 1;
}

static bool write_flash(void *arg, const uint8_t *tag, unsigned copy, const uint8_t *in)
{
	flash_t *f = arg;
	const int i = find(f, tag, true);
	f->writes++;
	if (f->refuse) return false;
	if (f->silent) return true;
	const size_t size = f->cut < 0 ? AKA_RECORD_SIZE : (size_t)f->cut;
	if (!f->present[i][copy]) memset(f->data[i][copy], 0xff, AKA_RECORD_SIZE);
	if (size) f->present[i][copy] = true;
	memcpy(f->data[i][copy], in, size);
	return f->cut < 0;
}

static aka_storage_t storage(flash_t *f)
{
	return (aka_storage_t){ .read = read_flash, .write = write_flash, .arg = f };
}

static void hex(const char *text, uint8_t *out, size_t size)
{
	CHECK(strlen(text) == 2 * size);
	for (size_t i = 0; i < size; i++) {
		unsigned v;
		CHECK(sscanf(text + 2 * i, "%2x", &v) == 1);
		out[i] = (uint8_t)v;
	}
}

static uint8_t K[16], OPC[16];

/* Reto de red valido construido con las propias primitivas, ya contrastadas con TS 35.208. */
static void challenge(uint8_t seed, uint64_t seq, unsigned ind, uint8_t rand[16], uint8_t autn[16])
{
	uint8_t ak[6], sqn[6];
	uint64_t value = seq << AKA_IND_BITS | ind;
	memset(rand, seed, 16);
	for (int i = 5; i >= 0; i--, value >>= 8) sqn[i] = (uint8_t)value;
	aka_f2345(K, OPC, rand, NULL, NULL, NULL, ak, NULL);
	for (int i = 0; i < 6; i++) autn[i] = sqn[i] ^ ak[i];
	autn[6] = 0x80;
	autn[7] = 0;
	aka_f1(K, OPC, rand, sqn, autn + 6, autn + 8, NULL);
}

static void official(void)
{
	static const size_t size[13] = { 16, 16, 6, 2, 16, 16, 8, 8, 8, 6, 16, 16, 6 };
	static const uint8_t key[16] = { 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15 };
	static const uint8_t cipher[16] = { 0x69, 0xc4, 0xe0, 0xd8, 0x6a, 0x7b, 0x04, 0x30,
					    0xd8, 0xcd, 0xb7, 0x80, 0x70, 0xb4, 0xc5, 0x5a };
	uint8_t plain[16], out[16];
	for (int i = 0; i < 16; i++) plain[i] = (uint8_t)(i * 0x11);
	aka_aes128(key, plain, out);
	CHECK(!memcmp(out, cipher, 16)); /* FIPS 197 C.1 */

	char line[1024];
	int sets = 0;
	FILE *file = fopen("ts35208.txt", "r");
	CHECK(file);
	while (fgets(line, sizeof(line), file)) {
		if (line[0] == '#') continue;
		uint8_t v[13][16], mac_a[8], mac_s[8], res[8], ck[16], ik[16], ak[6], ak_s[6];
		CHECK(strtok(line, " \r\n"));
		for (int i = 0; i < 13; i++) hex(strtok(NULL, " \r\n"), v[i], size[i]);
		aka_opc(v[0], v[4], out);
		aka_f1(v[0], v[5], v[1], v[2], v[3], mac_a, mac_s);
		aka_f2345(v[0], v[5], v[1], res, ck, ik, ak, ak_s);
		CHECK(!memcmp(out, v[5], 16) && !memcmp(mac_a, v[6], 8) && !memcmp(mac_s, v[7], 8));
		CHECK(!memcmp(res, v[8], 8) && !memcmp(ak, v[9], 6) && !memcmp(ck, v[10], 16));
		CHECK(!memcmp(ik, v[11], 16) && !memcmp(ak_s, v[12], 6));
		if (!sets++) { memcpy(K, v[0], 16); memcpy(OPC, v[5], 16); }
	}
	fclose(file);
	CHECK(sets == 20);
	printf("PASS AES FIPS 197 y Milenage: 20 juegos oficiales, 8 salidas cada uno\n");
}

static void differential(void)
{
	static const struct { const char *name; aka_result_t result; } names[] = {
		{ "OK", AKA_OK }, { "SYNC", AKA_SYNC }, { "MAC", AKA_MAC }, { "NOEPS", AKA_NOT_EPS } };
	static flash_t flash;
	char line[1024];
	int count[4] = { 0 }, reopened = 0;
	aka_sim_t sim;
	const aka_storage_t store = storage(&flash);
	flash.cut = -1;
	FILE *file = fopen("retos.txt", "r");
	CHECK(file && fgets(line, sizeof(line), file));
	CHECK(aka_open(&sim, K, OPC, &store) == AKA_OK);
	while (fgets(line, sizeof(line), file)) {
		uint8_t rand[16], autn[16], want[40];
		aka_response_t got;
		const bool reopen = strtok(line, " \r\n")[0] == 'R';
		hex(strtok(NULL, " \r\n"), rand, 16);
		hex(strtok(NULL, " \r\n"), autn, 16);
		const char *verdict = strtok(NULL, " \r\n"), *extra = strtok(NULL, " \r\n");
		if (reopen) {
			aka_close(&sim);
			CHECK(aka_open(&sim, K, OPC, &store) == AKA_OK);
			reopened++;
		}
		aka_forget_challenge(&sim);
		const aka_result_t rc = aka_authenticate(&sim, rand, autn, &got);
		int n = 0;
		while (strcmp(names[n].name, verdict)) n++;
		CHECK(rc == names[n].result);
		count[n]++;
		if (rc == AKA_OK) { hex(extra, want, 40); CHECK(!memcmp(got.res, want, 8) && !memcmp(got.ck, want + 8, 16) && !memcmp(got.ik, want + 24, 16)); }
		if (rc == AKA_SYNC) { hex(extra, want, 14); CHECK(!memcmp(got.auts, want, 14)); }
	}
	fclose(file);
	printf("PASS comparacion: %d aceptados, %d desincronizados, %d MAC falsa, %d sin bit EPS, %d reinicios\n",
	       count[0], count[1], count[2], count[3], reopened);
}

/* Corta la escritura en cada byte. Lo respondido nunca puede volver a aceptarse. */
static void power_cuts(void)
{
	uint8_t rand[16], autn[16], old_rand[16], old_autn[16];
	aka_response_t out;
	for (int cut = 0; cut < (int)AKA_RECORD_SIZE; cut++) {
		for (int before = 1; before <= 2; before++) {
			static flash_t flash;
			aka_sim_t sim;
			memset(&flash, 0, sizeof(flash));
			flash.cut = -1;
			const aka_storage_t store = storage(&flash);
			CHECK(aka_open(&sim, K, OPC, &store) == AKA_OK);
			for (int i = 1; i <= before; i++) {
				challenge((uint8_t)i, 100u + (unsigned)i, 3, old_rand, old_autn);
				CHECK(aka_authenticate(&sim, old_rand, old_autn, &out) == AKA_OK);
			}
			challenge(9, 200, 3, rand, autn);
			flash.cut = cut;
			CHECK(aka_authenticate(&sim, rand, autn, &out) == AKA_STORAGE);
			for (size_t i = 0; i < sizeof(out); i++) CHECK(((uint8_t *)&out)[i] == 0);
			flash.cut = -1;
			aka_close(&sim);
			CHECK(aka_open(&sim, K, OPC, &store) == AKA_OK);
			CHECK(aka_authenticate(&sim, old_rand, old_autn, &out) == AKA_SYNC);
			CHECK(aka_authenticate(&sim, rand, autn, &out) == AKA_OK);
			aka_close(&sim);
			CHECK(aka_open(&sim, K, OPC, &store) == AKA_OK);
			CHECK(aka_authenticate(&sim, rand, autn, &out) == AKA_SYNC);
		}
	}
	printf("PASS cortes de luz: %d puntos de interrupcion, sin repeticiones aceptadas\n", 2 * AKA_RECORD_SIZE);
}

static void behaviour(void)
{
	static flash_t flash;
	uint8_t rand[16], autn[16], other[16];
	aka_response_t first, again;
	aka_sim_t sim, second;
	const aka_storage_t store = storage(&flash);
	flash.cut = -1;
	CHECK(aka_open(&sim, K, OPC, &store) == AKA_OK);
	challenge(1, 50, 0, rand, autn);
	CHECK(aka_authenticate(&sim, rand, autn, &first) == AKA_OK);
	const int writes = flash.writes;
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_OK && !memcmp(&first, &again, sizeof(first)));
	CHECK(flash.writes == writes); /* retransmision: misma respuesta, sin gastar flash */
	aka_forget_challenge(&sim);
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_SYNC && flash.writes == writes);

	challenge(2, 51, 0, rand, autn);
	flash.refuse = true;
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_STORAGE);
	flash.refuse = false;
	flash.silent = true; /* dice que guardo y no guardo */
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_STORAGE);
	flash.silent = false;
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_OK);

	/* Lo mismo con ambas copias ya escritas: la relectura devuelve un registro valido pero antiguo. */
	challenge(3, 52, 0, rand, autn);
	flash.silent = true;
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_STORAGE);
	flash.silent = false;
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_OK);

	/* Otra SIM no comparte contador ni borra el de la primera. */
	memcpy(other, K, 16);
	other[0] ^= 1;
	CHECK(aka_open(&second, other, OPC, &store) == AKA_OK && second.seq[0] == 0);
	aka_close(&second);
	aka_close(&sim);
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_ARGUMENT);
	CHECK(aka_open(&sim, K, OPC, &store) == AKA_OK);
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_SYNC);

	flash.read_error = true;
	CHECK(aka_open(&second, K, OPC, &store) == AKA_STORAGE);
	flash.read_error = false;

	/* Con las dos copias danadas no se reinicia en silencio. */
	flash.data[0][0][20] ^= 1;
	flash.data[0][1][20] ^= 1;
	CHECK(aka_open(&sim, K, OPC, &store) == AKA_STATE_LOST);
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_STATE_LOST);
	CHECK(aka_reset_counter(&sim) == AKA_OK);
	CHECK(aka_authenticate(&sim, rand, autn, &again) == AKA_OK);
	printf("PASS retransmision, fallos de flash, varias SIM y estado perdido\n");
}

int main(void)
{
	official();
	differential();
	power_cuts();
	behaviour();
	return 0;
}
