/* SPDX-License-Identifier: AGPL-3.0-or-later */
#ifndef JOINT_FILTER_H
#define JOINT_FILTER_H

#include <math.h>
#include <stddef.h>

/* Holds the slow CFO, robust fast CFO, and post-adjustment phase tracks. */
typedef struct {
    double slow;
    double fast;
    double phase;
    double initial;
    double last_age;
    double history[3];
    int count;
    int history_count;
    int history_next;
    int has_age;
} joint_t;

/* Start both CFO tracks at the supplied absolute frequency offset in Hz. */
static inline void joint_init(joint_t *j, double initial)
{
    if (!j) return;
    j->slow = initial;
    j->fast = initial;
    j->phase = 0.0;
    j->initial = initial;
    j->last_age = 0.0;
    j->history[0] = initial;
    j->history[1] = initial;
    j->history[2] = initial;
    j->count = 0;
    j->history_count = 0;
    j->history_next = 0;
    j->has_age = 0;
}

/* Update absolute CFO and post-adjustment SFO residual tracks. */
static inline int joint_update(joint_t *j, double age, double observed_hz,
                               double residual_us)
{
    double innovation, median, dt, alpha, a, b, c;

    if (!j || !isfinite(age) || !isfinite(observed_hz) ||
        !isfinite(residual_us) || fabs(observed_hz) > 7500.0 ||
        (j->has_age && age <= j->last_age)) return 0;

    innovation = observed_hz - j->slow;
    if (fabs(innovation) > 400.0)
        j->slow += 0.05 * innovation;

    j->history[j->history_next] = observed_hz;
    j->history_next = (j->history_next + 1) % 3;
    if (j->history_count < 3) ++j->history_count;
    if (j->history_count == 3) {
        a = j->history[0];
        b = j->history[1];
        c = j->history[2];
        if (a > b) { double t = a; a = b; b = t; }
        if (b > c) { double t = b; b = c; c = t; }
        if (a > b) { double t = a; a = b; b = t; }
        median = b;
        dt = j->has_age ? age - j->last_age : 0.0;
        alpha = 1.0 - exp(-dt / 5.0);
        j->fast += alpha * (median - j->fast);
    }

    j->phase += 0.1 * (residual_us - j->phase);
    j->last_age = age;
    j->has_age = 1;
    ++j->count;
    return 1;
}

#endif /* JOINT_FILTER_H */
