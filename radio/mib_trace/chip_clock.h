/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Adapted from ChipCell main/cal.c for a 240 MHz CPU and 16 MS/s ADC. */
#pragma once
#include <limits.h>
#include <math.h>
#include <stdbool.h>
#include <stdint.h>

enum { chip_capacity = 24, chip_edge = 6, chip_min = 3 * chip_edge };

/* Compare physical PSS times before rounding the elapsed frame count. */
static inline int chip_predict(uint64_t t0, int raw0, int sfn, uint64_t t1, int raw1)
{
    if (t1 <= t0 || t1 - t0 > UINT64_C(2400000000) || (unsigned)sfn >= 1024 ||
        raw0 < 0 || raw1 < 0) return -1;
    double elapsed = (t1 - t0) / 240.0 + ((double)raw1 - raw0) / 16.0;
    int frames = (int)round(elapsed / 10000.0);
    if (frames < 1 || fabs(elapsed - frames * 10000.0) > 15.0 + 0.3 * frames) return -1;
    return (sfn + frames) & 1023;
}

/* Use measured cycles per frame directly. The capture grid already includes ppb. */
static inline int chip_project(uint64_t last, int gap, double period, uint64_t t)
{
    if (gap <= 0 || t <= last || !isfinite(period) || period <= 0) return INT_MIN;
    double samples = (period * gap - (double)(t - last)) * 0.064;
    return samples > INT_MIN && samples <= INT_MAX ? (int)lround(samples) : INT_MIN;
}

/* Keep cycle intervals in double precision even for long skipped gaps. */
static inline double chip_median(double *v, int n)
{
    if (n < 1 || n > chip_capacity) return NAN;
    for (int i = 1; i < n; i++) {
        double x = v[i];
        int j = i;
        while (j && v[j - 1] > x) {
            v[j] = v[j - 1];
            j--;
        }
        v[j] = x;
    }
    return 0.5 * (v[(n - 1) / 2] + v[n / 2]);
}

/* Calibrate only with coherent residuals measured after tuning the LO.
 * Test drift on the unfiltered edges before accepting the trimmed median. */
static inline bool chip_estimate(const float *hz, int n, int khz, float *result, int *used)
{
    *result = NAN;
    *used = 0;
    if (n < chip_min || n > chip_capacity || khz <= 0) return false;
    double v[chip_capacity], edge[chip_edge];
    for (int i = 0; i < n; i++) {
        if (!isfinite(hz[i]) || fabsf(hz[i]) > 20000) return false;
        v[i] = hz[i];
    }
    float limit = fminf(500, khz * .0002f);
    for (int i = 0; i < chip_edge; i++) edge[i] = hz[i];
    float first = (float)chip_median(edge, chip_edge);
    for (int i = 0; i < chip_edge; i++) edge[i] = hz[n - chip_edge + i];
    float drift = (float)chip_median(edge, chip_edge) - first;
    float center = (float)chip_median(v, n);
    for (int i = 0; i < n; i++) v[i] = fabsf(hz[i] - center);
    float mad = (float)chip_median(v, n);
    float radius = fminf(limit * .5f, fmaxf(100, 3.5f * mad));
    for (int i = 0; i < n; i++)
        if (fabsf(hz[i] - center) <= radius) v[(*used)++] = hz[i];
    int m = *used;
    if (m < chip_min || 3 * m < 2 * n || fabsf(drift) > limit * .75f) return false;
    float estimate = (float)chip_median(v, m);
    if ((float)(v[m - 1] - v[0]) > limit || fabsf(estimate) > khz * .008f) return false;
    *result = estimate;
    return true;
}

