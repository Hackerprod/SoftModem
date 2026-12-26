/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* SSS detection (36.211 6.11.2): the 62 tones of the symbol before the PSS (by layout), against the PSS's tones as
 * the channel; every group and frame half. Plain C. */
#include <math.h>
#include <string.h>

#include "cell_search.h"

static const float two_pi = 6.28318530718f;
/* The SSS's useful start before the PSS's, in samples at CS_FS: FDD normal, FDD extended, TDD normal, TDD extended. */
static const float sss_lead[4] = {71.354f, 83.333f, 214.583f, 250.0f};

/* The m-sequences s~, c~, z~ (x(0..4) = 0 0 0 0 1), as +-1. */
static void msequences(int8_t s[31], int8_t c[31], int8_t z[31])
{
	uint8_t xs[31] = {0, 0, 0, 0, 1}, xc[31] = {0, 0, 0, 0, 1}, xz[31] = {0, 0, 0, 0, 1};
	for (int i = 0; i < 26; i++) {
		xs[i + 5] = (xs[i + 2] + xs[i]) & 1;
		xc[i + 5] = (xc[i + 3] + xc[i]) & 1;
		xz[i + 5] = (xz[i + 4] + xz[i + 2] + xz[i + 1] + xz[i]) & 1;
	}
	for (int i = 0; i < 31; i++) s[i] = 1 - 2 * xs[i], c[i] = 1 - 2 * xc[i], z[i] = 1 - 2 * xz[i];
}

void cs_sss_values(int nid1, int nid2, int sf, int8_t d[62])
{
	int8_t s[31], c[31], z[31];
	msequences(s, c, z);
	const int q1 = nid1 / 30, q = (nid1 + q1 * (q1 + 1) / 2) / 30, m = nid1 + q * (q + 1) / 2;
	const int m0 = m % 31, m1 = (m0 + m / 31 + 1) % 31;
	for (int n = 0; n < 31; n++) {
		const int s0 = s[(n + m0) % 31], s1 = s[(n + m1) % 31];
		const int c0 = c[(n + nid2) % 31], c1 = c[(n + nid2 + 3) % 31];
		const int z0 = z[(n + m0 % 8) % 31], z1 = z[(n + m1 % 8) % 31];
		d[2 * n] = (int8_t)((sf ? s1 : s0) * c0);
		d[2 * n + 1] = (int8_t)(sf ? s0 * c1 * z1 : s1 * c1 * z0);
	}
}

/* The 62 tones of the symbol whose useful part starts at t (samples, fractional), offset removed. */
static bool tones(const float *x, int n, float t, float cfo, float y[62][2])
{
	const int i0 = (int)lroundf(t);
	if (i0 < 0 || i0 + CS_PSS_LEN > n) return false;
	for (int k = 0; k < 62; k++) {
		const float f = (cs_tone_hz(k) + cfo) / CS_FS;
		float re = 0, im = 0;
		for (int m = 0; m < CS_PSS_LEN; m++) {
			const float a = -two_pi * f * ((float)(i0 + m) - t), c = cosf(a), s = sinf(a);
			const float xr = x[2 * (i0 + m)], xi = x[2 * (i0 + m) + 1];
			re += xr * c - xi * s;
			im += xr * s + xi * c;
		}
		y[k][0] = re;
		y[k][1] = im;
	}
	return true;
}

/* Preserve the strongest two hypotheses for each parallel detector arm. */
static void global_add(struct sss_global_diag *diag, int arm, float value,
                       const struct pss_cand *p, bool half, int nid1, int sf, int layout, float frozen)
{
    struct cs_ident *w = &diag->winner[arm];
    if (value > w->sss.metric) {
        w->sss.second = w->sss.metric;
        w->sss.metric = value;
        w->sss.nid1 = nid1; w->sss.sf = sf; w->sss.layout = (enum cs_layout)layout;
        w->pss = *p; w->half = half; w->pci = 3 * nid1 + p->nid2;
        if (!arm) diag->frozen_norm = frozen;
    } else if (value > w->sss.second) w->sss.second = value;
}

/* Reproduce cs_identify ranking while accumulating four independent diagnostic arms. */
void sss_global_detect(const float *x0, int n0, const float *x1, int n1,
                       const struct pss_hit *hit, struct sss_global_diag *diag)
{
    struct cs_ident root[4] = {0}, filtered[4] = {0};
    float root_frozen = 0;
    bool have_filtered[4] = {false};
    memset(diag, 0, sizeof(*diag));
    for (int r = 0; r < 3; r++) {
        if (hit->cand[r][0].metric < CS_PSS_MIN) continue;
        struct cs_ident per_root[4] = {0};
        float per_root_frozen = 0;
        for (int c = 0; c < CS_PSS_CANDS && hit->cand[r][c].metric > 0; c++) {
            struct pss_cand a = hit->cand[r][c], b = hit->cand[r][c];
            pss_refine(x0, n0, &a); pss_refine(x1, n1, &b);
            bool half = b.metric > a.metric;
            struct pss_cand p = half ? b : a;
            const float *x = half ? x1 : x0;
            int n = half ? n1 : n0;
            struct sss_global_diag candidate = {0};
            float ptones[62][2], stones[62][2], h[62][2], z[62][2], zn[62][2];
            if (!tones(x, n, (float)p.pos, p.cfo_hz, ptones)) continue;
            for (int k = 0; k < 62; k++) {
                float dr, di; cs_pss_value(p.nid2, k, &dr, &di);
                h[k][0] = ptones[k][0] * dr + ptones[k][1] * di;
                h[k][1] = ptones[k][1] * dr - ptones[k][0] * di;
            }
            for (int layout = 0; layout < 4; layout++) {
                if (!tones(x, n, (float)p.pos - sss_lead[layout], p.cfo_hz, stones)) continue;
                float energy = 0, hmean = 0;
                for (int k = 0; k < 62; k++) {
                    z[k][0] = stones[k][0] * h[k][0] + stones[k][1] * h[k][1];
                    z[k][1] = stones[k][1] * h[k][0] - stones[k][0] * h[k][1];
                    energy += z[k][0] * z[k][0] + z[k][1] * z[k][1];
                    hmean += h[k][0] * h[k][0] + h[k][1] * h[k][1];
                }
                if (energy <= 0 || hmean <= 0) continue;
                float floor = hmean / 62.0f * 0.01f, en = 0, ep = 0;
                for (int k = 0; k < 62; k++) {
                    float h2 = h[k][0] * h[k][0] + h[k][1] * h[k][1];
                    float den = sqrtf(h2 + floor);
                    zn[k][0] = z[k][0] / den; zn[k][1] = z[k][1] / den;
                    en += zn[k][0] * zn[k][0] + zn[k][1] * zn[k][1];
                    int q = (17 * k) % 62;
                    ep += z[q][0] * z[q][0] + z[q][1] * z[q][1];
                }
                if (en <= 0 || ep <= 0) continue;
                for (int nid1 = 0; nid1 < 168; nid1++) for (int sf = 0; sf < 2; sf++) {
                    int8_t d[62]; cs_sss_values(nid1, p.nid2, sf, d);
                    float rr[4] = {0}, ii[4] = {0};
                    for (int k = 0; k < 62; k++) {
                        int q = (17 * k) % 62;
                        rr[0] += d[k] * z[k][0]; ii[0] += d[k] * z[k][1];
                        rr[1] += d[k] * zn[k][0]; ii[1] += d[k] * zn[k][1];
                        rr[2] += d[k] * z[q][0]; ii[2] += d[k] * z[q][1];
                        rr[3] += d[k] * zn[q][0]; ii[3] += d[k] * zn[q][1];
                    }
                    float den[4] = {62.0f * energy, 62.0f * en, 62.0f * ep, 62.0f * en};
                    for (int arm = 0; arm < 4; arm++) {
                        float value = (rr[arm] * rr[arm] + ii[arm] * ii[arm]) / den[arm];
                        float frozen = (rr[1] * rr[1] + ii[1] * ii[1]) / den[1];
                        global_add(&candidate, arm, value, &p, half, nid1, sf * 5, layout, frozen);
                    }
                }
            }
            for (int arm = 0; arm < 4; arm++) {
                struct cs_ident *cw = &candidate.winner[arm];
                if (cw->sss.metric > per_root[arm].sss.metric) {
                    per_root[arm] = *cw;
                    if (!arm) per_root_frozen = candidate.frozen_norm;
                }
            }
        }
        for (int arm = 0; arm < 4; arm++) {
            struct cs_ident *cw = &per_root[arm];
            if (cw->sss.metric > root[arm].sss.metric) {
                root[arm] = *cw;
                if (!arm) root_frozen = per_root_frozen;
            }
            bool valid = cw->sss.metric >= CS_SSS_MIN &&
                cw->sss.metric >= 1.8f * cw->sss.second && cw->sss.layout == CS_FDD_NORMAL &&
                cw->pss.metric >= CS_PSS_MIN && fabsf(cw->pss.cfo_hz) <= 50000;
            if (valid && (!have_filtered[arm] || cw->sss.metric > filtered[arm].sss.metric)) {
                filtered[arm] = *cw; have_filtered[arm] = true;
            }
        }
    }
    for (int arm = 0; arm < 4; arm++) {
        diag->winner[arm] = root[arm];
        diag->selected[arm] = filtered[arm];
        diag->accepted[arm] = have_filtered[arm] && filtered[arm].sss.sf == 0;
    }
    diag->frozen_norm = root_frozen;
}

void sss_detect(const float *x, int n, const struct pss_cand *pss, struct sss_hit *hit)
{
	float h[62][2], y[62][2], zr[62], zi[62];
	memset(hit, 0, sizeof(*hit));
	if (!tones(x, n, (float)pss->pos, pss->cfo_hz, h)) return;
	for (int k = 0; k < 62; k++) { /* H = Y conj(d) */
		float dr, di;
		cs_pss_value(pss->nid2, k, &dr, &di);
		const float hr = h[k][0] * dr + h[k][1] * di, hi = h[k][1] * dr - h[k][0] * di;
		h[k][0] = hr;
		h[k][1] = hi;
	}
	for (int layout = 0; layout < 4; layout++) {
		if (!tones(x, n, (float)pss->pos - sss_lead[layout], pss->cfo_hz, y)) continue;
		float energy = 0;
		for (int k = 0; k < 62; k++) { /* Z = Y conj(H) */
			zr[k] = y[k][0] * h[k][0] + y[k][1] * h[k][1];
			zi[k] = y[k][1] * h[k][0] - y[k][0] * h[k][1];
			energy += zr[k] * zr[k] + zi[k] * zi[k];
		}
		if (energy <= 0) continue;
		for (int nid1 = 0; nid1 < 168; nid1++) {
			for (int sf = 0; sf < 2; sf++) {
				int8_t d[62];
				cs_sss_values(nid1, pss->nid2, sf, d);
				float re = 0, im = 0;
				for (int k = 0; k < 62; k++) re += d[k] * zr[k], im += d[k] * zi[k];
				const float v = (re * re + im * im) / (62.0f * energy);
				if (v > hit->metric) {
					hit->second = hit->metric;
					hit->metric = v;
					hit->nid1 = nid1;
					hit->sf = 5 * sf;
					hit->layout = (enum cs_layout)layout;
				} else if (v > hit->second) {
					hit->second = v;
				}
			}
		}
	}
}

int cs_identify(const float *x0, int n0, const float *x1, int n1, const struct pss_cand *cands,
		struct cs_ident *out)
{
	memset(out, 0, sizeof(*out));
	for (int c = 0; c < CS_PSS_CANDS && cands[c].metric > 0; c++) {
		struct pss_cand a = cands[c], b = cands[c];
		pss_refine(x0, n0, &a);
		pss_refine(x1, n1, &b);
		const bool half = b.metric > a.metric;
		struct sss_hit s;
		sss_detect(half ? x1 : x0, half ? n1 : n0, half ? &b : &a, &s);
		if (s.metric > out->sss.metric) {
			out->pss = half ? b : a;
			out->sss = s;
			out->half = half;
		}
	}
	out->pci = 3 * out->sss.nid1 + out->pss.nid2;
	const float m = out->sss.metric, second = out->sss.second;
	return m >= CS_SSS_MIN && m >= 1.8f * second ? 2 : m >= CS_SSS_WEAK && m >= 2.0f * second ? 1 : 0;
}
