/* SPDX-License-Identifier: AGPL-3.0-or-later */
#ifndef JOINT_CP_H
#define JOINT_CP_H

#include <math.h>
#include <stdint.h>

/* Estimate CFO from cyclic prefixes, or return prior when confidence is low. */
static inline float joint_cp(const uint32_t *words, int n, int start,
                             float prior, float *rho2, int *used)
{
    int32_t sum_i = 0, sum_q = 0;
    double sx, sy, sxx = 0.0, syy = 0.0;
    double cr = 0.0, ci = 0.0, f, two_pi = 6.2831853071795864769;
    int slot, sym, included = 0;

    if (used) *used = 0;
    if (rho2) *rho2 = 0.0f;
    if (!words || n <= 0 || start < 0 || start > 640 || !isfinite(prior)) return prior;

    /* First remove the global DC component from the captured samples. */
    for (int i = 0; i < n; ++i) {
        sum_i += (int32_t)esp_sdr_rx_i(words[i]);
        sum_q += (int32_t)esp_sdr_rx_q(words[i]);
    }
    sx = (double)sum_i / n;
    sy = (double)sum_q / n;

    /* Walk two slots and accumulate complete, guarded CP correlations. */
    for (slot = 0; slot < 2; ++slot) {
        int complete=0;
        for (sym = 0; sym < 7; ++sym) {
            /* Convert each absolute LTE sample index once, avoiding cumulative rounding. */
            int offset = sym == 0 ? 0 : 1104 + (sym-1)*1096;
            int cp = sym == 0 ? 83 : 75;
            int cp_start = ((start + offset)*25 + 12)/24 + slot*8000;
            int first = cp_start + 8;
            int last = cp_start + cp - 8;
            if (first < 0 || cp_start + cp + 1067 > n) continue;
            ++complete;
            ++included;
            for (int k = first; k < last; ++k) {
                int yi = k + 1066;
                double xr, xi, yr, yiq, ar, ai;
                xr = esp_sdr_rx_i(words[k]) - sx;
                xi = esp_sdr_rx_q(words[k]) - sy;
                yr = (esp_sdr_rx_i(words[yi]) - sx) / 3.0 +
                     2.0 * (esp_sdr_rx_i(words[yi + 1]) - sx) / 3.0;
                yiq = (esp_sdr_rx_q(words[yi]) - sy) / 3.0 +
                      2.0 * (esp_sdr_rx_q(words[yi + 1]) - sy) / 3.0;
                ar = xr * yr + xi * yiq;
                ai = xi * yr - xr * yiq;
                cr += ar;
                ci += ai;
                sxx += xr * xr + xi * xi;
                syy += yr * yr + yiq * yiq;
            }
        }
        if (complete<4) return prior;
    }
    if (included < 10 || sxx <= 0.0 || syy <= 0.0) return prior;
    f = -atan2(ci, cr) * 15000.0 / two_pi;
    if (rho2) *rho2 = (float)((cr * cr + ci * ci) / (sxx * syy));
    if (!isfinite(f)) return prior;
    if (f < -7500.0 || f > 7500.0) return prior;
    if (used) *used = 1;
    return (float)f;
}

#endif /* JOINT_CP_H */
