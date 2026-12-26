/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Include after sss.c to share the existing symbol timing and tone extraction. */
#include "track_diag.h"

/* Inspect the IEEE exponent as integer data even under finite math assumptions. */
static bool diag_finite(float v)
{
    uint32_t bits;
    _Static_assert(sizeof(bits) == sizeof(v), "Expected binary32");
    memcpy(&bits, &v, sizeof(bits));
    return (bits & UINT32_C(0x7f800000)) != UINT32_C(0x7f800000);
}

/* Keep the original search order for ties and independent runners up. */
static void track_add(struct sss_hit *w, float v, int layout, int group, int half_index)
{
    if (v > w->metric) {
        w->second = w->metric;
        w->metric = v;
        w->layout = (enum cs_layout)layout;
        w->nid1 = group;
        w->sf = 5 * half_index;
    } else if (v > w->second) {
        w->second = v;
    }
}

/* Share symbol extraction and sequence generation across both decisions. */
void track_detect(const float *x, int n, const struct pss_cand *p, struct sss_hit hits[2])
{
    float h[62][2], y[62][2], zr[62], zi[62], nr[62], ni[62];
    memset(hits, 0, 2 * sizeof(*hits));
    if (!tones(x, n, (float)p->pos, p->cfo_hz, h)) return;
    float hmean = 0;
    for (int k = 0; k < 62; k++) {
        float dr, di;
        cs_pss_value(p->nid2, k, &dr, &di);
        const float hr = h[k][0] * dr + h[k][1] * di, hi = h[k][1] * dr - h[k][0] * di;
        h[k][0] = hr;
        h[k][1] = hi;
        hmean += hr * hr + hi * hi;
    }
    for (int layout = 0; layout < 4; layout++) {
        if (!tones(x, n, (float)p->pos - sss_lead[layout], p->cfo_hz, y)) continue;
        float energy = 0;
        for (int k = 0; k < 62; k++) {
            zr[k] = y[k][0] * h[k][0] + y[k][1] * h[k][1];
            zi[k] = y[k][1] * h[k][0] - y[k][0] * h[k][1];
            energy += zr[k] * zr[k] + zi[k] * zi[k];
        }
        if (energy <= 0) continue;
        float en = 0;
        bool norm = diag_finite(energy) && diag_finite(hmean) && hmean > 0;
        if (norm) {
            const float floor_power = hmean / 62.0f * 0.01f;
            for (int k = 0; k < 62; k++) {
                float h2 = h[k][0] * h[k][0] + h[k][1] * h[k][1];
                float den = sqrtf(h2 + floor_power);
                nr[k] = zr[k] / den;
                ni[k] = zi[k] / den;
                en += nr[k] * nr[k] + ni[k] * ni[k];
            }
            norm = diag_finite(en) && en > 0;
        }
        for (int group = 0; group < 168; group++) {
            for (int sf = 0; sf < 2; sf++) {
                int8_t d[62];
                cs_sss_values(group, p->nid2, sf, d);
                float re = 0, im = 0;
                for (int k = 0; k < 62; k++) re += d[k] * zr[k], im += d[k] * zi[k];
                track_add(&hits[0], (re * re + im * im) / (62.0f * energy), layout, group, sf);
                if (!norm) continue;
                float a = 0, b = 0;
                for (int k = 0; k < 62; k++) {
                    a += d[k] * nr[k];
                    b += d[k] * ni[k];
                }
                float v = (a * a + b * b) / (62.0f * en);
                if (diag_finite(v)) track_add(&hits[1], v, layout, group, sf);
            }
        }
    }
}
