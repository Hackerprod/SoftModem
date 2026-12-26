/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* La secuencia es cerrada. Una repeticion no puede reparar un estado fallido. */
static void focal_step(unsigned from, unsigned to, bool valid)
{
    if (focal_attempt.state)
        focal_attempt.state = valid && focal_attempt.state == from ? to : FOCAL_BAD;
}

/* Examinar el exponente de binary32 aun bajo fast math. No reinterpretar punteros. */
static bool focal_finite(float x)
{
    uint32_t bits;
    _Static_assert(sizeof x == sizeof bits, "FOCAL binary32");
    memcpy(&bits, &x, sizeof bits);
    return (bits & UINT32_C(0x7f800000)) != UINT32_C(0x7f800000);
}

/* Usar el ganador y el merito originales. Solo las otras dos correlaciones
 * compiten por el segundo puesto. El empate se decide antes de cuantizar. */
static bool focal_grid(int sf, int cfi, float best, float metric, float energy,
                       const float scores[3])
{
    if (sf != 5 || cfi < 1 || cfi > 3 || !focal_finite(best) || !focal_finite(metric) ||
        !focal_finite(energy) || !focal_finite(scores[0]) || !focal_finite(scores[1]) ||
        !focal_finite(scores[2]) || energy < 0 || metric < -1 || metric > 1 ||
        best != scores[cfi - 1]) return false;
    float second = scores[cfi == 1 ? 1 : 0];
    for (int q = 0; q < 3; q++) {
        if (q == cfi - 1) continue;
        if (scores[q] > best || (q < cfi - 1 && scores[q] == best)) return false;
        if (scores[q] > second) second = scores[q];
    }
    const bool tie = best == second;
    const float margin = (best - second) / (energy + 1e-9f);
    if (!focal_finite(margin) || margin < 0 || margin > 2 ||
        (tie && (cfi == 3 || margin != 0))) return false;
    /* El producto en doble conserva los bits de binary32 hasta el redondeo. */
    const int merit = (int)lround((double)metric * 10000.0);
    const unsigned gap = (unsigned)lround((double)margin * 10000.0);
    if (merit < -10000 || merit > 10000 || gap > 20000) return false;
    uint8_t *out = focal_attempt.value;
    out[0] = FOCAL_VALID | (tie ? FOCAL_TIE : 0) | cfi;
    out[1] = (uint8_t)merit;
    out[2] = (uint8_t)((uint16_t)merit >> 8);
    out[3] = (uint8_t)gap;
    out[4] = (uint8_t)(gap >> 8);
    return true;
}
