#include "nas_ue.h"

#include <string.h>

static void wipe(void *data, size_t size)
{
	volatile uint8_t *p = data;
	while (size--) *p++ = 0;
}

/* SHA-256, FIPS 180-4 */
typedef struct { uint32_t h[8]; uint8_t block[64]; size_t used; uint64_t total; } sha_t;

static uint32_t ror(uint32_t v, unsigned n) { return v >> n | v << (32 - n); }

static void sha_block(sha_t *s)
{
	static const uint32_t k[64] = {
		0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
		0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
		0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
		0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
		0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
		0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
		0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
		0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
	};
	uint32_t w[64], v[8];
	for (unsigned i = 0; i < 16; i++)
		w[i] = (uint32_t)s->block[4 * i] << 24 | (uint32_t)s->block[4 * i + 1] << 16 |
		       (uint32_t)s->block[4 * i + 2] << 8 | s->block[4 * i + 3];
	for (unsigned i = 16; i < 64; i++)
		w[i] = w[i - 16] + w[i - 7] + (ror(w[i - 15], 7) ^ ror(w[i - 15], 18) ^ w[i - 15] >> 3) +
		       (ror(w[i - 2], 17) ^ ror(w[i - 2], 19) ^ w[i - 2] >> 10);
	memcpy(v, s->h, sizeof(v));
	for (unsigned i = 0; i < 64; i++) {
		const uint32_t a = v[0], e = v[4];
		const uint32_t t1 = v[7] + (ror(e, 6) ^ ror(e, 11) ^ ror(e, 25)) + ((e & v[5]) ^ (~e & v[6])) + k[i] + w[i];
		const uint32_t t2 = (ror(a, 2) ^ ror(a, 13) ^ ror(a, 22)) + ((a & v[1]) ^ (a & v[2]) ^ (v[1] & v[2]));
		memmove(v + 1, v, 7 * sizeof(v[0]));
		v[4] += t1;
		v[0] = t1 + t2;
	}
	for (unsigned i = 0; i < 8; i++) s->h[i] += v[i];
	wipe(w, sizeof(w));
	wipe(v, sizeof(v));
	s->used = 0;
}

static void sha_start(sha_t *s)
{
	static const uint32_t h[8] = { 0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
				       0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19 };
	memset(s, 0, sizeof(*s));
	memcpy(s->h, h, sizeof(h));
}

static void sha_add(sha_t *s, const uint8_t *data, size_t length)
{
	s->total += length;
	while (length--) {
		s->block[s->used++] = *data++;
		if (s->used == 64) sha_block(s);
	}
}

static void sha_end(sha_t *s, uint8_t out[32])
{
	const uint64_t bits = s->total * 8;
	uint8_t byte = 0x80;
	sha_add(s, &byte, 1);
	byte = 0;
	while (s->used != 56) sha_add(s, &byte, 1);
	for (int i = 7; i >= 0; i--) { byte = (uint8_t)(bits >> (8 * i)); sha_add(s, &byte, 1); }
	for (unsigned i = 0; i < 32; i++) out[i] = (uint8_t)(s->h[i / 4] >> (24 - 8 * (i % 4)));
	wipe(s, sizeof(*s));
}

/* Las claves de este modulo son de 32 octetos, nunca mayores que un bloque. */
void nas_hmac_sha256(const uint8_t *key, size_t key_length, const uint8_t *data, size_t length, uint8_t out[32])
{
	sha_t s;
	uint8_t pad[64] = { 0 };
	if (key_length > sizeof(pad)) { memset(out, 0, 32); return; }
	memcpy(pad, key, key_length);
	for (unsigned i = 0; i < 64; i++) pad[i] ^= 0x36;
	sha_start(&s);
	sha_add(&s, pad, sizeof(pad));
	sha_add(&s, data, length);
	sha_end(&s, out);
	for (unsigned i = 0; i < 64; i++) pad[i] ^= 0x36 ^ 0x5c;
	sha_start(&s);
	sha_add(&s, pad, sizeof(pad));
	sha_add(&s, out, 32);
	sha_end(&s, out);
	wipe(pad, sizeof(pad));
}

static void header(uint8_t out[8], uint32_t count, unsigned bearer, unsigned downlink)
{
	for (unsigned i = 0; i < 4; i++) out[i] = (uint8_t)(count >> (24 - 8 * i));
	out[4] = (uint8_t)(bearer << 3 | downlink << 2);
	out[5] = out[6] = out[7] = 0;
}

static void twice(uint8_t v[16])
{
	const uint8_t carry = (uint8_t)(0u - (v[0] >> 7)) & 0x87;
	for (unsigned i = 0; i < 15; i++) v[i] = (uint8_t)(v[i] << 1 | v[i + 1] >> 7);
	v[15] = (uint8_t)(v[15] << 1) ^ carry;
}

/* 128-EIA2: AES-CMAC sobre cabecera y mensaje, TS 33.401 B.2.3 */
void nas_eia2(const uint8_t key[16], uint32_t count, unsigned bearer, unsigned downlink, const uint8_t *data,
	      size_t length, uint8_t mac[4])
{
	uint8_t head[8], subkey[16] = { 0 }, state[16] = { 0 };
	const size_t total = length + 8;
	header(head, count, bearer, downlink);
	aka_aes128(key, subkey, subkey);
	twice(subkey);
	if (total % 16) twice(subkey);
	for (size_t i = 0; i < total; i++) {
		state[i % 16] ^= i < 8 ? head[i] : data[i - 8];
		if (i % 16 == 15 && i + 1 < total) aka_aes128(key, state, state);
	}
	if (total % 16) state[total % 16] ^= 0x80;
	for (unsigned i = 0; i < 16; i++) state[i] ^= subkey[i];
	aka_aes128(key, state, state);
	memcpy(mac, state, 4);
	wipe(subkey, sizeof(subkey));
	wipe(state, sizeof(state));
}

/* 128-EEA2: AES-CTR, TS 33.401 B.1.3 */
void nas_eea2(const uint8_t key[16], uint32_t count, unsigned bearer, unsigned downlink, uint8_t *data, size_t length)
{
	uint8_t counter[16] = { 0 }, stream[16];
	header(counter, count, bearer, downlink);
	for (size_t i = 0; i < length; i++) {
		if (i % 16 == 0) {
			const uint32_t block = (uint32_t)(i / 16);
			for (unsigned j = 0; j < 4; j++) counter[12 + j] = (uint8_t)(block >> (24 - 8 * j));
			aka_aes128(key, counter, stream);
		}
		data[i] ^= stream[i % 16];
	}
	wipe(stream, sizeof(stream));
}
