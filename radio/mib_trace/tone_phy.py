# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara la suma temporal de BOUNDARY y el filtro por tono en la misma SI."""
from make_gap import once


TABLE = r"""/* La calibracion y la medida nunca coinciden en la misma asignacion. */
struct smooth_calibration {
    struct smooth_pair a, b;
};
struct tone_pair {
    cplxf xa, xb, ya, yb;
    float gain, gain0, gain1;
};
union smooth_dual {
    struct smooth_calibration calibration;
    struct tone_pair tone;
};
_Static_assert(sizeof(union smooth_dual) == 44, "Tamano de par TONE inesperado");"""


GAINS = r"""/* Reutilizar el orden de las operaciones y el umbral de BOUNDARY.
 * Las tres divisiones se hacen al construir o renovar el par. */
static inline bool tone_gain(cplxf x, cplxf y, float *gain)
{
    struct smooth_pair pair = {x, y, 0.0f};
    if (!smooth_gain(&pair)) return false;
    *gain = pair.gain;
    return true;
}

static inline bool tone_gains(struct tone_pair *p)
{
    return tone_gain(p->xa + p->xb, p->ya + p->yb, &p->gain) &&
           tone_gain(2.0f * p->xa, 2.0f * p->yb, &p->gain0) &&
           tone_gain(2.0f * p->xb, 2.0f * p->ya, &p->gain1);
}

"""


INIT = r"""                if (!measured) {
                    struct smooth_calibration *c = &pairs[i].calibration;
                    if (!smooth_channel(&c->a, raw[p], raw[p + 2], off, a, b) ||
                        !smooth_channel(&c->b, table->h[p], table->h[p + 2], off, a, b))
                        return false;
                } else {
                    /* Ambos filtros usan los mismos cuatro tonos interpolados. */
                    struct tone_pair *t = &pairs[i].tone;
                    t->xa = crs_interp(table->h[p], off, a);
                    t->xb = crs_interp(table->h[p], off, b);
                    t->ya = crs_interp(table->h[p + 2], off, a);
                    t->yb = crs_interp(table->h[p + 2], off, b);
                    if (!tone_gains(t)) return false;
                }"""


REFRESH = r"""                /* Solo cambia un puerto del par pero afecta a las tres ganancias. */
                struct tone_pair *t = &pairs[j].tone;
                const cplxf ha = crs_interp(h, off, a), hb = crs_interp(h, off, b);
                if (symbol == 8) {
                    t->ya = ha;
                    t->yb = hb;
                } else {
                    t->xa = ha;
                    t->xb = hb;
                }
                if (!tone_gains(t)) return false;"""


SOFT = r"""/* Adaptacion de los indices y potencias de srsRAN 4G bajo AGPL-3.0-or-later
 * lib/src/phy/mimo/precoding.c lineas 698 a 755
 * commit 9d2aac7dcbc65f3bce8b9f1dd77a6fe631fd477a
 * La escala y el orden de las componentes siguen siendo los de sfbc_soft. */
static inline void tone_soft(const union smooth_dual *p, cplxf r0, cplxf r1,
                             float bits[4], float bits_b[4], bool measured)
{
    if (!measured) {
        smooth_soft(&p->calibration.a, r0, r1, bits);
        smooth_soft(&p->calibration.b, r0, r1, bits_b);
        return;
    }

    /* El control suma los tonos como la rama temporal de BOUNDARY. */
    const struct tone_pair *t = &p->tone;
    sfbc_soft(r0, r1, t->xa + t->xb, t->ya + t->yb, bits, false);
    for (int i = 0; i < 4; i++) bits[i] *= t->gain;

    /* La primera salida toma xa con yb y la segunda xb con ya. */
    const float ar = crealf(r0), ai = cimagf(r0), br = crealf(r1), bi = cimagf(r1);
    const float ur = 2.0f * crealf(t->xa), ui = 2.0f * cimagf(t->xa);
    const float vr = 2.0f * crealf(t->yb), vi = 2.0f * cimagf(t->yb);
    bits_b[0] = (ur * ar + ui * ai + vr * br + vi * bi) * t->gain0;
    bits_b[1] = (ur * ai - ui * ar + vi * br - vr * bi) * t->gain0;
    const float wr = 2.0f * crealf(t->xb), wi = 2.0f * cimagf(t->xb);
    const float zr = 2.0f * crealf(t->ya), zi = 2.0f * cimagf(t->ya);
    bits_b[2] = (wr * br + wi * bi - zr * ar - zi * ai) * t->gain1;
    bits_b[3] = (wr * bi - wi * br - zi * ar + zr * ai) * t->gain1;
}

"""


def transform(text):
    """Cambiar solo la tabla y el combinador de los pares de SI publica."""
    if text.count('struct smooth_dual') != 5 or 'struct tone_pair' in text:
        raise ValueError('Se requiere la tabla original de BOUNDARY')
    text = once(text, '''struct smooth_dual {
    struct smooth_pair a, b;
};''', TABLE)
    text = text.replace('struct smooth_dual', 'union smooth_dual')
    anchor = '/* Interpolar cada tono como en sfbc_fstd.'
    text = once(text, anchor, GAINS + anchor)
    anchor = 'const struct quality_row *q, struct smooth_row *row)'
    text = once(text, anchor, anchor[:-1] + ', bool measured)')
    text = once(text, '''                if (!smooth_channel(&pairs[i].a, raw[p], raw[p + 2], off, a, b) ||
                    !smooth_channel(&pairs[i].b, table->h[p], table->h[p + 2], off, a, b))
                    return false;''', INIT)
    text = once(text, '''                cplxf sum = crs_interp(h, off, a) + crs_interp(h, off, b);
                struct smooth_pair *current = &pairs[j].b;
                if (symbol == 8) current->y = sum;
                else current->x = sum;
                if (!smooth_gain(current)) return false;''', REFRESH)
    anchor = 'struct late_row {'
    text = once(text, anchor, SOFT + anchor)
    text = once(text, 'smooth_prepare(table, control, quality, smt)',
                'smooth_prepare(table, control, quality, smt, late != NULL)')
    return once(text, '''                    smooth_soft(&p->a, r0, r1, bits);
                    smooth_soft(&p->b, r0, r1, bits_b);''',
                '                    tone_soft(p, r0, r1, bits, bits_b, late != NULL);')
