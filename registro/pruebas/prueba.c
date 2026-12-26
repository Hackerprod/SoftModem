/* Sin red: vectores publicados, repeticion exacta de un alta grabada contra Open5GS y entradas hostiles.
 * Uso: prueba transcripcion.txt */
#include "../nas_ue.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { printf("FALLO linea %d: %s\n", __LINE__, #x); exit(1); } } while (0)

typedef struct { uint8_t data[2][AKA_RECORD_SIZE]; bool present[2]; } memory_t;

static int load(void *arg, const uint8_t *tag, unsigned copy, uint8_t *record)
{
	memory_t *m = arg;
	(void)tag;
	if (!m->present[copy]) return 0;
	memcpy(record, m->data[copy], AKA_RECORD_SIZE);
	return 1;
}

static bool store(void *arg, const uint8_t *tag, unsigned copy, const uint8_t *record)
{
	memory_t *m = arg;
	(void)tag;
	memcpy(m->data[copy], record, AKA_RECORD_SIZE);
	return m->present[copy] = true;
}

static size_t unhex(const char *text, uint8_t *out, size_t max)
{
	size_t n = 0;
	for (; n < max; n++) {
		unsigned value = 0;
		for (int i = 0; i < 2; i++) {
			const char c = text[2 * n + i];
			if (c >= '0' && c <= '9') value = value * 16 + (unsigned)(c - '0');
			else if (c >= 'a' && c <= 'f') value = value * 16 + (unsigned)(c - 'a') + 10;
			else return n;
		}
		out[n] = (uint8_t)value;
	}
	return n;
}

static bool same(const uint8_t *data, size_t length, const char *text)
{
	uint8_t expected[NAS_UE_MAX_PDU];
	return unhex(text, expected, sizeof(expected)) == length && !memcmp(expected, data, length);
}

static void vectors(void)
{
	uint8_t key[32], data[64], out[32];
	/* RFC 4231, caso 2 */
	nas_hmac_sha256((const uint8_t *)"Jefe", 4, (const uint8_t *)"what do ya want for nothing?", 28, out);
	CHECK(same(out, 32, "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"));
	/* TS 33.401 C.1, conjunto 1 de 128-EEA2: 253 bits, el ultimo octeto se compara sin su relleno */
	unhex("d3c5d592327fb11c4035c6680af8c6d1", key, 16);
	unhex("981ba6824c1bfb1ab485472029b71d808ce33e2cc3c0b5fc1f3de8a6dc66b1f0", data, 32);
	nas_eea2(key, 0x398a59b4, 0x15, 1, data, 32);
	data[31] &= 0xf8;
	CHECK(same(data, 32, "e9fed8a63d155304d71df20bf3e82214b20ed7dad2f233dc3c22d7bdeeed8e78"));
	/* TS 33.401 C.2, conjunto 2 de 128-EIA2 */
	unhex("484583d5afe082ae", data, 8);
	nas_eia2(key, 0x398a59b4, 0x1a, 1, data, 8, out);
	CHECK(same(out, 4, "b93787e6"));
}

static nas_ue_t ue;
static aka_sim_t sim;
static memory_t memory;

static void start(void)
{
	static const nas_ue_config_t config = { "001010000000001", "0010100000000101", "go.mono", { 0x00, 0xf1, 0x10 } };
	const aka_storage_t storage = { load, store, &memory };
	uint8_t k[16], opc[16];
	memset(&memory, 0, sizeof(memory));
	unhex("465b5ce8b199b49faa5f0a2ee238a6bc", k, 16);
	unhex("cd63cb71954a9f4e48a5994e37a02baf", opc, 16);
	CHECK(aka_open(&sim, k, opc, &storage) == AKA_OK);
	CHECK(nas_ue_init(&ue, &sim, &config));
}

static char lines[64][2048];
static unsigned count;

static size_t apply(const char *line, uint8_t *out)
{
	uint8_t pdu[NAS_UE_MAX_PDU];
	size_t length = 0;
	if (line[0] == 'A') return nas_ue_attach(&ue, out);
	if (line[1] == 'E') return nas_ue_detach(&ue, out);
	nas_ue_receive(&ue, pdu, unhex(line + 5, pdu, sizeof(pdu)), out, &length);
	return length;
}

/* El modem no usa azar: la misma entrada debe producir los mismos octetos que acepto la red. */
static void replay(void)
{
	uint8_t out[NAS_UE_MAX_REPLY];
	bool attached = false;
	start();
	for (unsigned i = 0; i + 1 < count; i += 2) {
		const size_t length = apply(lines[i], out);
		const char *expected = strstr(lines[i + 1], "out=");
		CHECK(expected ? same(out, length, expected + 4) : length == 0);
		attached |= ue.state == NAS_UE_REGISTERED;
	}
	CHECK(attached);
	aka_close(&sim);
}

static uint32_t seed = 1;
static uint32_t next(void) { seed ^= seed << 13; seed ^= seed >> 17; return seed ^= seed << 5; }

/* En cada punto del alta llegan mensajes estropeados. Ninguno puede registrar el equipo ni impedir el alta buena. */
static void hostile(void)
{
	uint8_t out[NAS_UE_MAX_REPLY], pdu[NAS_UE_MAX_PDU];
	unsigned injected = 0;
	for (unsigned round = 0; round < 300; round++) {
		start();
		for (unsigned i = 0; i + 1 < count; i += 2) {
			if (lines[i][0] == 'D' && lines[i][1] == 'O') for (unsigned j = 0; j < 20; j++) {
				const nas_ue_t before = ue;
				const aka_sim_t sim_before = sim;
				const memory_t memory_before = memory;
				size_t length = unhex(lines[i] + 5, pdu, sizeof(pdu)), size;
				if (j % 4 == 0) length = next() % length; /* siempre cortado */
				else if (j % 4 == 1) { length = next() % sizeof(pdu); for (size_t n = 0; n < length; n++) pdu[n] = (uint8_t)next(); pdu[0] &= 0x47; }
				else pdu[next() % length] ^= (uint8_t)(1u << next() % 8);
				const nas_event_t event = nas_ue_receive(&ue, pdu, length, out, &size);
				CHECK(size <= sizeof(out));
				CHECK(event != NAS_ATTACHED && ue.state != NAS_UE_REGISTERED);
				if (before.secure) CHECK(event == NAS_IGNORED || (pdu[0] >> 4) == 3);
				ue = before;
				sim = sim_before;
				memory = memory_before;
				injected++;
			}
			apply(lines[i], out);
			if (ue.state == NAS_UE_REGISTERED) break;
		}
		CHECK(ue.state == NAS_UE_REGISTERED);
	}
	static uint8_t accepted[NAS_UE_MAX_PDU];
	/* Analizadores internos con la proteccion ya superada: una red autentica pero defectuosa. */
	for (unsigned round = 0; round < 200000; round++) {
		size_t size, length = 8 + next() % 120;
		if (round % 2000 == 0) {
			start();
			for (unsigned i = 0; i + 1 < count && ue.state != NAS_UE_REGISTERED; i += 2) {
				/* La aceptacion descifrada sirve de semilla. */
				if (lines[i][0] == 'D') {
					const size_t n = unhex(lines[i] + 5, pdu, sizeof(pdu));
					if (n > 40 && pdu[0] == 0x27) nas_eea2(ue.key_enc, pdu[5], 0, 1, pdu + 6, n - 6);
					memcpy(accepted, pdu, n);
				}
				apply(lines[i], out);
			}
		}
		memcpy(pdu, accepted, length);
		for (unsigned n = 1 + next() % 4; n; n--) pdu[6 + next() % (length - 6)] = (uint8_t)next();
		pdu[0] = 0x17;
		pdu[5] = (uint8_t)ue.downlink;
		nas_eia2(ue.key_int, ue.downlink, 0, 1, pdu + 5, length - 5, pdu + 1);
		ue.state = round % 2 ? NAS_UE_WAITING : NAS_UE_REGISTERED;
		nas_ue_receive(&ue, pdu, length, out, &size);
		CHECK(size <= sizeof(out));
	}
	printf("PASS %u mensajes estropeados y 200000 autenticos pero defectuosos\n", injected);
}

static nas_event_t command(const char *text, unsigned alter, uint8_t *out, size_t *size)
{
	uint8_t pdu[64], key[32];
	const uint8_t s[7] = { 0x15, 2, 0, 1, 2, 0, 1 };
	const size_t length = 6 + unhex(text, pdu + 6, sizeof(pdu) - 6);
	nas_hmac_sha256(ue.kasme, 32, s, sizeof(s), key);
	pdu[0] = 0x37;
	pdu[5] = 0;
	nas_eia2(key + 16, 0, 0, 1, pdu + 5, length - 5, pdu + 1);
	pdu[1] ^= (uint8_t)alter;
	return nas_ue_receive(&ue, pdu, length, out, size);
}

/* La firma es correcta: solo el contenido delata el ataque o el error de la red. */
static void commands(void)
{
	static const struct { const char *text; unsigned alter; nas_event_t event; const char *reply; } cases[] = {
		{ "075d200102a020", 0, NAS_REPLY, "075f17" },     /* EIA0: sin integridad */
		{ "075d210102a020", 0, NAS_REPLY, "075f17" },     /* EIA1: no anunciado */
		{ "075d120102a020", 0, NAS_REPLY, "075f17" },     /* EEA1: no anunciado */
		{ "075d2201028020", 0, NAS_REPLY, "075f17" },     /* capacidades rebajadas en el camino */
		{ "075d220103a02040", 0, NAS_REPLY, "075f17" },   /* capacidades que nunca se enviaron */
		{ "075d220102a020", 1, NAS_REPLY, "075f18" },     /* firma falsa */
		{ "075d220202a020", 0, NAS_IGNORED, "" },         /* otra clave */
		{ "075d2201", 0, NAS_IGNORED, "" },               /* cortada */
		{ "075d220109a020", 0, NAS_IGNORED, "" },         /* longitud imposible */
	};
	uint8_t out[NAS_UE_MAX_REPLY], pdu[NAS_UE_MAX_PDU];
	size_t size;
	start();
	apply(lines[0], out);
	unhex(lines[2] + 5, pdu, sizeof(pdu));
	apply(lines[2], out);
	CHECK(ue.fresh && ue.ksi == 1);
	for (size_t i = 0; i < sizeof(cases) / sizeof(cases[0]); i++) {
		CHECK(command(cases[i].text, cases[i].alter, out, &size) == cases[i].event);
		CHECK(same(out, size, cases[i].reply) && !ue.secure);
	}
	CHECK(command("075d220102a020c1", 0, out, &size) == NAS_REPLY && ue.secure && out[0] == 0x47);
	/* La misma orden otra vez es una repeticion; sin seguridad previa la red ya no puede volver atras. */
	CHECK(command("075d220102a020c1", 0, out, &size) == NAS_IGNORED);
	unhex("074403", pdu, 3);
	CHECK(nas_ue_receive(&ue, pdu, 3, out, &size) == NAS_IGNORED && ue.state == NAS_UE_WAITING);
	puts("PASS ordenes de seguridad firmadas pero inaceptables");
}

int main(int argc, char **argv)
{
	vectors();
	puts("PASS vectores publicados");
	if (argc < 2) return 0;
	FILE *f = fopen(argv[1], "r");
	CHECK(f);
	while (count < 64 && fgets(lines[count], sizeof(lines[0]), f)) count++;
	fclose(f);
	CHECK(count >= 10);
	replay();
	puts("PASS alta grabada, octeto a octeto");
	commands();
	hostile();
	return 0;
}
