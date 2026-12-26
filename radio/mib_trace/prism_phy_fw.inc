/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <float.h>
/* Reconstruir tambien subnormales aunque el hardware tenga FTZ o DAZ activos. */
static bool prism_bits_to_double(uint32_t bits, double *value)
{
    const unsigned exponent = (bits >> 23) & 0xffU;
    const uint32_t fraction = bits & UINT32_C(0x7fffff);
    if (exponent == 0xffU) return false;
    double magnitude;
    if (!exponent) magnitude = (double)fraction * 0x1p-149;
    else {
        float normal;
        memcpy(&normal, &bits, sizeof normal);
        *value = (double)normal;
        return true;
    }
    *value = (bits >> 31) ? -magnitude : magnitude;
    return true;
}

static bool prism_read_float(const float *value, double *out)
{
    uint32_t bits;
    _Static_assert(sizeof *value == sizeof bits, "PRISM binary32");
    memcpy(&bits, value, sizeof bits);
    return prism_bits_to_double(bits, out);
}

static bool prism_read_complex(const cplxf *value, double *re, double *im)
{
    uint32_t bits[2];
    _Static_assert(sizeof(cplxf) == sizeof bits, "PRISM complex binary32");
    memcpy(bits, value, sizeof bits);
    return prism_bits_to_double(bits[0], re) && prism_bits_to_double(bits[1], im);
}

/* Cuantizar despues del redondeo a diezmilimos usando aritmetica entera. */
static unsigned prism_quantize(double value)
{
    long v = lround(value * 10000.0);
    if (v < 0) v = 0;
    if (v > 10000) v = 10000;
    return (unsigned)((126 * v + 5000) / 10000);
}

/* Medir 32 simbolos blandos y 16 pares locales de pilotos sin cambiar CFI. */
static bool prism_metrics(const float soft[32], const int ks[16],
                          const cplxf *h0, const cplxf *h1,
                          const cplxf *h2, const cplxf *h3,
                          uint8_t *c_code, uint8_t *d_code)
{
    if (!soft || !ks || !h0 || !h1 || !h2 || !h3 || !c_code || !d_code) return false;
    uint8_t d_value, c_value;
    double sum_abs = 0.0, sum_sq = 0.0;
    for (unsigned i = 0; i < 32; i++) {
        double x;
        if (!prism_read_float(&soft[i], &x)) return false;
        sum_abs += fabs(x);
        sum_sq += x * x;
    }
    if (sum_sq == 0.0) d_value = 127;
    else {
        double d = 1.0 - (sum_abs * sum_abs) / (32.0 * sum_sq);
        const double tol = 128.0 * DBL_EPSILON;
        if (!(d >= -tol && d <= 31.0 / 32.0 + tol)) return false;
        if (d < 0.0) d = 0.0;
        if (d > 31.0 / 32.0) d = 31.0 / 32.0;
        d_value = (uint8_t)prism_quantize(d);
    }

    const cplxf *ports[4] = {h0, h1, h2, h3};
    double ar_energy = 0.0, br_energy = 0.0, sum_re = 0.0, sum_im = 0.0;
    for (unsigned r = 0; r < 4; r++) {
        for (unsigned k = 0; k < 4; k++) {
            const unsigned i = 4U * r + k;
            if (ks[i] < 0 || ks[i] >= 600 || (unsigned)ks[i] / 12U != (unsigned)ks[4U * r] / 12U)
                return false;
            for (unsigned prev = 0; prev < i; prev++) if (ks[prev] == ks[i]) return false;
        }
        const unsigned rb = (unsigned)ks[4U * r] / 12U;
        if (rb >= 50) return false;
        for (unsigned prior = 0; prior < r; prior++)
            if ((unsigned)ks[4U * prior] / 12U == rb) return false;
        const unsigned j = 2U * ((unsigned)ks[4U * r] / 12U);
        if (j + 1U >= NCRS) return false;
        for (unsigned port = 0; port < 4; port++) {
            double a_re, a_im, b_re, b_im;
            if (!prism_read_complex(&ports[port][j], &a_re, &a_im) ||
                !prism_read_complex(&ports[port][j + 1], &b_re, &b_im)) return false;
            ar_energy += a_re * a_re + a_im * a_im;
            br_energy += b_re * b_re + b_im * b_im;
            sum_re += a_re * b_re + a_im * b_im;
            sum_im += a_re * b_im - a_im * b_re;
        }
    }
    if (ar_energy == 0.0 || br_energy == 0.0) c_value = 127;
    else {
        double c = hypot(sum_re, sum_im) / (sqrt(ar_energy) * sqrt(br_energy));
        if (!(c >= 0.0 && c <= 1.0 + 128.0 * DBL_EPSILON)) return false;
        if (c > 1.0) c = 1.0;
        c_value = (uint8_t)prism_quantize(c);
    }
    *d_code = d_value;
    *c_code = c_value;
    return true;
}
