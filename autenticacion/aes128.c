/* AES-128 de cifrado (FIPS 197) sin tablas: tiempo independiente de la clave. */
#include "aka.h"

#include <string.h>

static uint8_t twice(uint8_t x)
{
	return (uint8_t)(x << 1 ^ (0x1bu & (0u - (x >> 7))));
}

static uint8_t multiply(uint8_t a, uint8_t b)
{
	uint8_t r = 0;
	for (int i = 0; i < 8; i++) {
		r ^= (uint8_t)(a & (0u - (b & 1u)));
		a = twice(a);
		b >>= 1;
	}
	return r;
}

/* x^254 es el inverso en GF(2^8), con 0 -> 0. */
static uint8_t substitute(uint8_t x)
{
	const uint8_t x2 = multiply(x, x), x3 = multiply(x2, x), x6 = multiply(x3, x3), x12 = multiply(x6, x6);
	const uint8_t x15 = multiply(x12, x3), x30 = multiply(x15, x15), x60 = multiply(x30, x30);
	const uint8_t x120 = multiply(x60, x60), x126 = multiply(x120, x6), x127 = multiply(x126, x);
	const uint8_t inverse = multiply(x127, x127);
	uint8_t s = inverse, r = inverse;
	for (int i = 0; i < 4; i++) {
		r = (uint8_t)(r << 1 | r >> 7);
		s ^= r;
	}
	return s ^ 0x63u;
}

void aka_aes128(const uint8_t key[16], const uint8_t in[16], uint8_t out[16])
{
	uint8_t k[16], s[16], t[16], round = 1;
	memcpy(k, key, 16);
	for (int i = 0; i < 16; i++) s[i] = in[i] ^ k[i];
	for (int n = 1; n <= 10; n++) {
		for (int i = 0; i < 16; i++) t[i] = substitute(s[(i + 4 * (i % 4)) % 16]);
		for (int i = 0; i < 4; i++) k[i] ^= substitute(k[12 + (i + 1) % 4]);
		k[0] ^= round;
		round = twice(round);
		for (int i = 4; i < 16; i++) k[i] ^= k[i - 4];
		for (int c = 0; c < 16; c += 4) {
			const uint8_t all = t[c] ^ t[c + 1] ^ t[c + 2] ^ t[c + 3];
			for (int i = 0; i < 4; i++)
				s[c + i] = n == 10 ? t[c + i] : (uint8_t)(t[c + i] ^ all ^ twice(t[c + i] ^ t[c + (i + 1) % 4]));
		}
		for (int i = 0; i < 16; i++) s[i] ^= k[i];
	}
	memcpy(out, s, 16);
	volatile uint8_t *p = k, *q = s, *r = t;
	for (int i = 0; i < 16; i++) p[i] = q[i] = r[i] = 0;
}
