/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Include after sss.c to share the existing symbol timing and tone extraction. */
#include "cross_diag.h"
#include <limits.h>

enum {
    diag_level = 1, diag_margin = 2, diag_empty = 4, diag_invalid = 8,
    diag_bounds = 16, diag_group = 32, diag_layout = 64, diag_half = 128
};

/* Inspect the IEEE exponent as integer data even under finite math assumptions. */
static bool diag_finite(float v)
{
    uint32_t bits;
    _Static_assert(sizeof(bits) == sizeof(v), "Expected binary32");
    memcpy(&bits, &v, sizeof(bits));
    return (bits & UINT32_C(0x7f800000)) != UINT32_C(0x7f800000);
}

struct diag_pair {
    struct sss_hit best;
    float expected;
    int second_id;
};

/* Strict inequalities preserve the order of ties in sss_detect. */
static void diag_add(struct diag_pair *pair, struct sss_summary *out, float v,
                     int layout, int group, int half_index, int expected)
{
    if (!diag_finite(v)) {
        out->flags |= diag_invalid;
        return;
    }
    struct sss_hit *w = &pair->best;
    int id = (layout * 168 + group) * 2 + half_index;
    if (id == expected) pair->expected = v;
    if (v > w->metric) {
        w->second = w->metric;
        pair->second_id = (w->layout * 168 + w->nid1) * 2 + (w->sf != 0);
        w->metric = v;
        w->layout = (enum cs_layout)layout;
        w->nid1 = group;
        w->sf = 5 * half_index;
    } else if (v > w->second) {
        w->second = v;
        pair->second_id = id;
    }
}

/* A zero mask means no valid layout. Partial coverage remains explicit. */
static void diag_mark(struct sss_summary *out, int count, int reason)
{
    for (int i = 0; i < count; i++) out[i].flags |= reason;
}

static int diag_energy(float energy)
{
    if (!diag_finite(energy)) return diag_invalid;
    return energy > 0 ? 0 : diag_empty;
}

/* At fixed timing and CFO all arms share one channel and the same Z. */
static void diag_search(const float *x, int n, const struct pss_cand *p, int pos,
                        int expected, struct diag_pair *pairs, struct sss_summary *out, int count)
{
    float h[62][2], y[62][2], zr[62], zi[62], nr[62], ni[62];
    if (!diag_finite(p->cfo_hz)) {
        diag_mark(out, count, diag_invalid);
        return;
    }
    if (!tones(x, n, (float)pos, p->cfo_hz, h)) {
        diag_mark(out, count, diag_bounds);
        return;
    }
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
        if (!tones(x, n, (float)pos - sss_lead[layout], p->cfo_hz, y)) {
            diag_mark(out, count, diag_bounds);
            continue;
        }
        float energy = 0;
        for (int k = 0; k < 62; k++) {
            zr[k] = y[k][0] * h[k][0] + y[k][1] * h[k][1];
            zi[k] = y[k][1] * h[k][0] - y[k][0] * h[k][1];
            energy += zr[k] * zr[k] + zi[k] * zi[k];
        }
        int reason = diag_energy(energy);
        if (reason) {
            diag_mark(out, count, reason);
            continue;
        }
        out[0].mask |= 1U << layout;
        float en = 0;
        bool norm = count >= 2;
        if (norm) {
            reason = diag_energy(hmean);
            if (!reason) {
                const float floor_power = hmean / 62.0f * 0.01f;
                for (int k = 0; k < 62; k++) {
                    float h2 = h[k][0] * h[k][0] + h[k][1] * h[k][1];
                    float den = sqrtf(h2 + floor_power);
                    nr[k] = zr[k] / den;
                    ni[k] = zi[k] / den;
                    en += nr[k] * nr[k] + ni[k] * ni[k];
                }
                reason = diag_energy(en);
            }
            if (reason) {
                diag_mark(out + 1, count - 1, reason);
                norm = false;
            } else {
                out[1].mask |= 1U << layout;
                if (count == 3) out[2].mask |= 1U << layout;
            }
        }
        for (int group = 0; group < 168; group++) {
            for (int sf = 0; sf < 2; sf++) {
                int8_t d[62];
                cs_sss_values(group, p->nid2, sf, d);
                float re = 0, im = 0;
                for (int k = 0; k < 62; k++) re += d[k] * zr[k], im += d[k] * zi[k];
                diag_add(pairs, out, (re * re + im * im) / (62.0f * energy), layout, group, sf, expected);
                if (!norm) continue;
                float a = 0, b = 0, c = 0, e = 0;
                for (int k = 0; k < 62; k++) {
                    a += d[k] * nr[k];
                    b += d[k] * ni[k];
                    if (count == 3) {
                        int q = (17 * k) % 62;
                        c += d[k] * nr[q];
                        e += d[k] * ni[q];
                    }
                }
                diag_add(pairs + 1, out + 1, (a * a + b * b) / (62.0f * en), layout, group, sf, expected);
                if (count == 3) diag_add(pairs + 2, out + 2, (c * c + e * e) / (62.0f * en), layout, group, sf, expected);
            }
        }
    }
}

/* Avoid converting invalid measurements to integers under fast math. */
static int diag_score(float x)
{
    return diag_finite(x) && x >= 0 && x < 2 ? (int)lround((double)x * 1000000.0) : INT_MIN;
}

/* Use the actual original result for reported decisions even on disagreement. */
void sss_compare(const float *x, int n, const struct pss_cand *p, int expected_group,
                 int nominal_pos, float base_hz, const struct sss_hit *original, struct sss_row *row)
{
    struct diag_pair pairs[cross_count] = {0};
    struct pss_cand base = *p;
    base.cfo_hz = base_hz;
    int expected = 2 * expected_group;
    row->dt = nominal_pos - p->pos;
    /* Keep timing and frequency independent. No further peak search. */
    diag_search(x, n, p, p->pos, expected, pairs + cross_peak, row->arm + cross_peak, 3);
    diag_search(x, n, p, nominal_pos, expected, pairs + cross_nominal, row->arm + cross_nominal, 2);
    diag_search(x, n, &base, p->pos, expected, pairs + cross_base_peak, row->arm + cross_base_peak, 2);
    diag_search(x, n, &base, nominal_pos, expected, pairs + cross_base_nominal, row->arm + cross_base_nominal, 2);
    const struct sss_hit *w = &pairs[0].best;
    row->eq = w->metric == original->metric && w->second == original->second &&
        w->nid1 == original->nid1 && w->sf == original->sf && w->layout == original->layout;
    for (int i = 0; i < cross_count; i++) {
        w = i ? &pairs[i].best : original;
        struct sss_summary *a = &row->arm[i];
        a->max = diag_score(w->metric);
        a->sec = diag_score(w->second);
        a->exp = diag_score(pairs[i].expected);
        if (a->max == INT_MIN || a->sec == INT_MIN || a->exp == INT_MIN) a->flags |= diag_invalid;
        if (w->metric >= CS_SSS_MIN) a->flags |= diag_level;
        if (w->metric >= 1.8f * w->second) a->flags |= diag_margin;
        if (!(w->metric > 0)) continue;
        if (w->nid1 != expected_group) a->flags |= diag_group;
        if (w->layout != CS_FDD_NORMAL) a->flags |= diag_layout;
        if (w->sf) a->flags |= diag_half;
        /* Expose differences only when the runner up belongs to this winner. */
        if (w->second > 0 && (i || row->eq) && !(a->flags & diag_invalid)) {
            int id = pairs[i].second_id;
            if ((id / 2) % 168 != w->nid1) a->rival |= 1;
            if (id / (2 * 168) != (int)w->layout) a->rival |= 2;
            if ((id & 1) != (w->sf != 0)) a->rival |= 4;
        }
        if ((a->mask & 1) && !(a->flags & diag_invalid) && (i || row->eq)) {
            bool first = !(a->flags & (diag_group | diag_layout | diag_half));
            bool second = w->second > 0 && pairs[i].second_id == expected;
            a->rank = first ? 1 : second ? 2 : 3;
        }
    }
}
