/* Trata el identificador igual SF0 y SF5? Codigo de NoModem sin tocar; solo se sustituye la FFT del chip. */
#include <malloc.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "cell_search.h"

void fft1024_fwd(float *d)
{
	enum { n = 1024 };
	for (int i = 1, j = 0; i < n; i++) {
		int b = n >> 1;
		for (; j & b; b >>= 1) j ^= b;
		j ^= b;
		if (i < j) for (int k = 0; k < 2; k++) { float t = d[2*i+k]; d[2*i+k] = d[2*j+k]; d[2*j+k] = t; }
	}
	for (int len = 2; len <= n; len <<= 1) for (int k = 0; k < len / 2; k++) {
		const float a = -6.28318530718f * k / len, c = cosf(a), s = sinf(a);
		for (int i = k; i < n; i += len) {
			float *p = d + 2 * i, *q = p + len, re = q[0] * c - q[1] * s, im = q[0] * s + q[1] * c;
			q[0] = p[0] - re; q[1] = p[1] - im; p[0] += re; p[1] += im;
		}
	}
}

int main(void)
{
	enum { n = BURST, runs = 200 };
	static uint32_t w[n];
	static float x0[4096], x1[4096];
	static const float noise[] = { 40, 80, 110, 130, 150, 170, 190, 220, 260 };
	uint32_t seed = 12345;
	if (pss_init()) return 1;
	printf("ruido | SF0 pico id/%d | SF5 pico id/%d | SF equivocada\n", runs, runs);
	for (unsigned z = 0; z < sizeof(noise) / sizeof(*noise); z++) {
		int ok[2] = {0}, wrong = 0;
		double peak[2] = {0};
		for (int i = 0; i < 2 * runs; i++) {
			const int half = i & 1, pci = (int)((seed = seed * 1664525U + 1013904223U) >> 8) % 504;
			const int at = 320 + 6933 + (int)((seed >> 9) % 200) - 100;
			const float cfo = (float)((int)(seed >> 7) % 6000 - 3000);
			cs_synth_words(w, n, at, pci, 5 * half, cfo, 60.0f, noise[z], &seed);
			const int a = cs_decimate(w, n, 0, x0), b = cs_decimate(w, n, CS_DEC / 2, x1);
			struct pss_hit h;
			pss_search(x0, a, CS_SHIFTS_WIDE, &h);
			peak[half] += h.cand[h.best][0].metric;
			struct cs_ident best = {0};
			for (int r = 0; r < 3; r++) {
				struct cs_ident id = {0};
				if (h.cand[r][0].metric < CS_PSS_MIN) continue;
				if (cs_identify(x0, a, x1, b, h.cand[r], &id) == 2 && id.sss.metric > best.sss.metric) best = id;
			}
			if (best.sss.metric && best.pci == pci) { if (best.sss.sf == 5 * half) ok[half]++; else wrong++; }
		}
		printf("%5.0f | %.2f %3d | %.2f %3d | %d\n", noise[z], peak[0] / runs, ok[0], peak[1] / runs, ok[1], wrong);
	}
	return 0;
}
