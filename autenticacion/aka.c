#include "aka.h"

#include <string.h>

#define RECORD_MAGIC 0x534b5131u /* "SKQ1" */

static void wipe(void *data, size_t size)
{
	volatile uint8_t *p = data;
	while (size--) *p++ = 0;
}

static bool equal(const uint8_t *a, const uint8_t *b, size_t size)
{
	uint8_t diff = 0;
	while (size--) diff |= (uint8_t)(*a++ ^ *b++);
	return diff == 0;
}

static void put(uint8_t *out, uint64_t value, unsigned bytes)
{
	while (bytes--) { out[bytes] = (uint8_t)value; value >>= 8; }
}

static uint64_t get(const uint8_t *in, unsigned bytes)
{
	uint64_t value = 0;
	while (bytes--) value = value << 8 | *in++;
	return value;
}

static uint32_t crc32(const uint8_t *data, size_t size)
{
	uint32_t crc = ~0u;
	while (size--) {
		crc ^= *data++;
		for (int i = 0; i < 8; i++) crc = crc >> 1 ^ (0xedb88320u & (0u - (crc & 1u)));
	}
	return ~crc;
}

/* OUT = E(rot(TEMP ^ OPc, r) ^ c) ^ OPc, TS 35.206 4.1 */
static void output(const uint8_t k[16], const uint8_t opc[16], const uint8_t temp[16], unsigned rotate,
		   uint8_t constant, uint8_t out[16])
{
	uint8_t block[16];
	for (unsigned i = 0; i < 16; i++) block[i] = temp[(i + rotate) % 16] ^ opc[(i + rotate) % 16];
	block[15] ^= constant;
	aka_aes128(k, block, out);
	for (unsigned i = 0; i < 16; i++) out[i] ^= opc[i];
	wipe(block, sizeof(block));
}

static void temporary(const uint8_t k[16], const uint8_t opc[16], const uint8_t rand[16], uint8_t temp[16])
{
	uint8_t block[16];
	for (unsigned i = 0; i < 16; i++) block[i] = rand[i] ^ opc[i];
	aka_aes128(k, block, temp);
	wipe(block, sizeof(block));
}

void aka_opc(const uint8_t k[16], const uint8_t op[16], uint8_t opc[16])
{
	uint8_t block[16];
	aka_aes128(k, op, block);
	for (unsigned i = 0; i < 16; i++) opc[i] = block[i] ^ op[i];
	wipe(block, sizeof(block));
}

void aka_f1(const uint8_t k[16], const uint8_t opc[16], const uint8_t rand[16], const uint8_t sqn[6],
	    const uint8_t amf[2], uint8_t mac_a[8], uint8_t mac_s[8])
{
	uint8_t temp[16], in[16], block[16], out[16];
	temporary(k, opc, rand, temp);
	memcpy(in, sqn, 6);
	memcpy(in + 6, amf, 2);
	memcpy(in + 8, in, 8);
	for (unsigned i = 0; i < 16; i++) block[i] = temp[i] ^ in[(i + 8) % 16] ^ opc[(i + 8) % 16];
	aka_aes128(k, block, out);
	for (unsigned i = 0; i < 16; i++) out[i] ^= opc[i];
	if (mac_a) memcpy(mac_a, out, 8);
	if (mac_s) memcpy(mac_s, out + 8, 8);
	wipe(temp, sizeof(temp));
	wipe(in, sizeof(in));
	wipe(block, sizeof(block));
	wipe(out, sizeof(out));
}

void aka_f2345(const uint8_t k[16], const uint8_t opc[16], const uint8_t rand[16], uint8_t res[8],
	       uint8_t ck[16], uint8_t ik[16], uint8_t ak[6], uint8_t ak_s[6])
{
	uint8_t temp[16], out[16];
	temporary(k, opc, rand, temp);
	output(k, opc, temp, 0, 1, out);
	if (ak) memcpy(ak, out, 6);
	if (res) memcpy(res, out + 8, 8);
	if (ck) output(k, opc, temp, 4, 2, ck);
	if (ik) output(k, opc, temp, 8, 4, ik);
	if (ak_s) {
		output(k, opc, temp, 12, 8, out);
		memcpy(ak_s, out, 6);
	}
	wipe(temp, sizeof(temp));
	wipe(out, sizeof(out));
}

static bool save(aka_sim_t *sim, const uint64_t seq[AKA_SLOTS])
{
	uint8_t record[AKA_RECORD_SIZE], check[AKA_RECORD_SIZE];
	const uint32_t generation = sim->generation + 1u;
	uint8_t *p = record;
	put(p, RECORD_MAGIC, 4); p += 4;
	memcpy(p, sim->tag, AKA_TAG_SIZE); p += AKA_TAG_SIZE;
	put(p, generation, 4); p += 4;
	for (unsigned i = 0; i < AKA_SLOTS; i++, p += 8) put(p, seq[i], 8);
	put(p, crc32(record, sizeof(record) - 4), 4);
	/* La copia anterior queda intacta si la escritura se corta. */
	const unsigned copy = generation & 1u;
	return sim->storage.write(sim->storage.arg, sim->tag, copy, record) &&
	       sim->storage.read(sim->storage.arg, sim->tag, copy, check) == 1 &&
	       !memcmp(record, check, sizeof(record));
}

static bool parse(const aka_sim_t *sim, const uint8_t record[AKA_RECORD_SIZE], uint32_t *generation,
		  uint64_t seq[AKA_SLOTS])
{
	if (get(record, 4) != RECORD_MAGIC || memcmp(record + 4, sim->tag, AKA_TAG_SIZE) ||
	    get(record + AKA_RECORD_SIZE - 4, 4) != crc32(record, AKA_RECORD_SIZE - 4)) return false;
	*generation = (uint32_t)get(record + 4 + AKA_TAG_SIZE, 4);
	for (unsigned i = 0; i < AKA_SLOTS; i++) seq[i] = get(record + 8 + AKA_TAG_SIZE + 8 * i, 8);
	return true;
}

aka_result_t aka_open(aka_sim_t *sim, const uint8_t k[16], const uint8_t opc[16], const aka_storage_t *storage)
{
	static const uint8_t label[16] = "SKYNET SQN tag1";
	uint8_t block[16], record[AKA_RECORD_SIZE];
	unsigned valid = 0, damaged = 0;
	if (!sim || !k || !opc || !storage || !storage->read || !storage->write) return AKA_ARGUMENT;
	memset(sim, 0, sizeof(*sim));
	memcpy(sim->k, k, 16);
	memcpy(sim->opc, opc, 16);
	sim->storage = *storage;
	for (unsigned i = 0; i < 16; i++) block[i] = label[i] ^ opc[i];
	aka_aes128(k, block, block);
	memcpy(sim->tag, block, AKA_TAG_SIZE);
	wipe(block, sizeof(block));

	for (unsigned copy = 0; copy < 2; copy++) {
		uint64_t seq[AKA_SLOTS];
		uint32_t generation;
		const int rc = storage->read(storage->arg, sim->tag, copy, record);
		if (rc < 0) { aka_close(sim); return AKA_STORAGE; }
		if (rc == 0) continue;
		if (!parse(sim, record, &generation, seq)) { damaged++; continue; }
		if (!valid++ || (int32_t)(generation - sim->generation) > 0) {
			sim->generation = generation;
			memcpy(sim->seq, seq, sizeof(seq));
		}
	}
	sim->ready = true;
	/* Una primera escritura cortada tambien cae aqui: no se distingue de una perdida real. */
	sim->lost = !valid && damaged;
	return sim->lost ? AKA_STATE_LOST : AKA_OK;
}

aka_result_t aka_authenticate(aka_sim_t *sim, const uint8_t rand[16], const uint8_t autn[16], aka_response_t *out)
{
	static const uint8_t zero[2] = { 0 };
	uint8_t ak[6], sqn[6], mac[8];
	aka_result_t result;
	if (!sim || !sim->ready || !rand || !autn || !out) return AKA_ARGUMENT;
	memset(out, 0, sizeof(*out));
	if (sim->lost) return AKA_STATE_LOST;
	/* La red retransmite el mismo reto si se pierde la respuesta (TS 24.301 5.4.2.3). */
	if (sim->cached && equal(rand, sim->last_rand, 16) && equal(autn, sim->last_autn, 16)) {
		*out = sim->last;
		return AKA_OK;
	}

	aka_f2345(sim->k, sim->opc, rand, out->res, out->ck, out->ik, ak, NULL);
	for (unsigned i = 0; i < 6; i++) sqn[i] = autn[i] ^ ak[i];
	aka_f1(sim->k, sim->opc, rand, sqn, autn + 6, mac, NULL);
	if (!equal(mac, autn + 8, 8)) { result = AKA_MAC; goto fail; }
	if (!(autn[6] & 0x80u)) { result = AKA_NOT_EPS; goto fail; }

	const uint64_t value = get(sqn, 6), seq = value >> AKA_IND_BITS;
	const unsigned ind = (unsigned)(value & (AKA_SLOTS - 1u));
	uint64_t highest = 0;
	unsigned highest_ind = 0;
	for (unsigned i = 0; i < AKA_SLOTS; i++) if (sim->seq[i] > highest) { highest = sim->seq[i]; highest_ind = i; }

	/* C.2.1 limita el salto hacia delante; C.2.2 exige novedad solo dentro de su indice. */
	if ((seq > highest && seq - highest > AKA_DELTA) || seq <= sim->seq[ind]) {
		uint8_t ak_s[6], sqn_ms[6];
		wipe(out, sizeof(*out));
		put(sqn_ms, highest << AKA_IND_BITS | highest_ind, 6);
		aka_f2345(sim->k, sim->opc, rand, NULL, NULL, NULL, NULL, ak_s);
		for (unsigned i = 0; i < 6; i++) out->auts[i] = sqn_ms[i] ^ ak_s[i];
		aka_f1(sim->k, sim->opc, rand, sqn_ms, zero, NULL, out->auts + 6);
		result = AKA_SYNC;
		goto done;
	}

	uint64_t next[AKA_SLOTS];
	memcpy(next, sim->seq, sizeof(next));
	next[ind] = seq;
	/* Sin contador guardado no se entrega respuesta: tras un corte se podria repetir el reto. */
	if (!save(sim, next)) { result = AKA_STORAGE; goto fail; }
	memcpy(sim->seq, next, sizeof(next));
	sim->generation++;
	memcpy(sim->last_rand, rand, 16);
	memcpy(sim->last_autn, autn, 16);
	sim->last = *out;
	sim->cached = true;
	result = AKA_OK;
	goto done;
fail:
	wipe(out, sizeof(*out));
done:
	wipe(ak, sizeof(ak));
	wipe(sqn, sizeof(sqn));
	wipe(mac, sizeof(mac));
	return result;
}

void aka_forget_challenge(aka_sim_t *sim)
{
	if (!sim) return;
	sim->cached = false;
	wipe(sim->last_rand, sizeof(sim->last_rand));
	wipe(sim->last_autn, sizeof(sim->last_autn));
	wipe(&sim->last, sizeof(sim->last));
}

aka_result_t aka_reset_counter(aka_sim_t *sim)
{
	static const uint64_t zero[AKA_SLOTS] = { 0 };
	if (!sim || !sim->ready) return AKA_ARGUMENT;
	aka_forget_challenge(sim);
	if (!save(sim, zero)) return AKA_STORAGE;
	sim->generation++;
	memset(sim->seq, 0, sizeof(sim->seq));
	sim->lost = false;
	return AKA_OK;
}

void aka_close(aka_sim_t *sim)
{
	if (sim) wipe(sim, sizeof(*sim));
}
