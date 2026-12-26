/* SPDX-License-Identifier: AGPL-3.0-or-later */
#ifndef ADAPT_CLOCK_H
#define ADAPT_CLOCK_H

#include <math.h>

/* Keep a short history so slow clock changes can be tracked robustly. */
#define ADAPT_CLOCK_HISTORY 6

typedef struct {
    double ppb;
    double intercept_us;
    double times[ADAPT_CLOCK_HISTORY];
    double phases_us[ADAPT_CLOCK_HISTORY];
    int count;
    double last_seconds;
} adapt_clock_t;

/* Initialize the phase model at the origin with the supplied frequency seed. */
static inline void adapt_init(adapt_clock_t *c, int seed_ppb)
{
    int i;
    if (!c) return;
    c->ppb = (double)seed_ppb;
    c->intercept_us = 0.0;
    c->count = 1;
    c->last_seconds = 0.0;
    for (i = 0; i < ADAPT_CLOCK_HISTORY; ++i) {
        c->times[i] = 0.0;
        c->phases_us[i] = 0.0;
    }
}

/* Predict phase in microseconds from the current robust linear model. */
static inline double adapt_predict(const adapt_clock_t *c, double seconds)
{
    if (!c || !isfinite(seconds)) return NAN;
    return c->intercept_us + seconds * c->ppb / 1000.0;
}

static inline void adapt_sort(double *v, int n)
{
    int i, j;
    for (i = 1; i < n; ++i) {
        double x = v[i];
        j = i;
        while (j > 0 && v[j - 1] > x) {
            v[j] = v[j - 1];
            --j;
        }
        v[j] = x;
    }
}

static inline double adapt_median(double *v, int n)
{
    adapt_sort(v, n);
    if (n & 1) return v[n / 2];
    return (v[n / 2 - 1] + v[n / 2]) * 0.5;
}

/* Add an increasing observation and robustly refit the rolling history. */
static inline int adapt_update(adapt_clock_t *c, double seconds, double phase_us)
{
    double t[ADAPT_CLOCK_HISTORY];
    double y[ADAPT_CLOCK_HISTORY];
    double slopes[15];
    double intercepts[ADAPT_CLOCK_HISTORY];
    double slope, intercept, residual, limit;
    int n, ns = 0, i, j;

    if (!c || !isfinite(seconds) || !isfinite(phase_us) || seconds <= c->last_seconds)
        return 0;

    residual = phase_us - adapt_predict(c, seconds);
    limit = 4.0 + 3.0 * (seconds - c->last_seconds);
    if (fabs(residual) > limit) return 0;

    n = c->count;
    for (i = 0; i < n; ++i) {
        t[i] = c->times[i];
        y[i] = c->phases_us[i];
    }
    if (n == ADAPT_CLOCK_HISTORY) {
        for (i = 0; i < n - 1; ++i) {
            t[i] = t[i + 1];
            y[i] = y[i + 1];
        }
        --n;
    }
    t[n] = seconds;
    y[n] = phase_us;
    ++n;

    for (i = 0; i < n; ++i) {
        for (j = i + 1; j < n; ++j) {
            double dt = t[j] - t[i];
            if (dt >= 1.0) slopes[ns++] = (y[j] - y[i]) / dt;
        }
    }
    if (ns == 0) return 0;
    slope = adapt_median(slopes, ns);
    if (!isfinite(slope) || fabs(slope) > 30.0) return 0;
    for (i = 0; i < n; ++i) intercepts[i] = y[i] - slope * t[i];
    intercept = adapt_median(intercepts, n);

    c->count = n;
    for (i = 0; i < n; ++i) {
        c->times[i] = t[i];
        c->phases_us[i] = y[i];
    }
    c->last_seconds = seconds;
    c->ppb = slope * 1000.0;
    c->intercept_us = intercept;
    return 1;
}

#endif
