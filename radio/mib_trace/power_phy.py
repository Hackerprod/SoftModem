# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara la comparacion de fiabilidad para grants de difusion publica SF5."""
from make_gap import once


DECL = r"""
struct power_row { uint16_t b, applied, err, zero, clip, bits; };
extern struct power_row *power_current;
"""


HELPERS = r"""
/* La aplicacion presta la fila durante una sola inspeccion de SI. */
struct power_row *power_current = NULL;

static inline void sfbc_soft(cplxf r0, cplxf r1, cplxf x, cplxf y, float soft[4], bool normalize);

/* Hay seis pares sin CRS y cuatro pares con CRS en cada PRB. */
struct power_pair {
    cplxf x, y;
    float weight;
};
struct power_prb {
    struct power_pair data[6], crs[4];
};

/* Un grupo de tres tonos con CRS deja dos tonos utiles. Sin CRS se
 * toman dos tonos contiguos. Las dos geometrias tienen paridad inicial par. */
static bool power_prepare(struct power_prb *table, const struct dl_control_crs *control,
                          int rb_start, int nprb, int cfi, int E)
{
    float total = 0.0f;
    int count = 0;
    for (int rb = 0; rb < nprb; rb++) {
        const int kabs = 12 * (rb_start + rb);
        int uses[2] = {0};
        /* La zona central omite el PRB completo en los simbolos de sincronismo. */
        for (int l = cfi; l < NSYM; l++) {
            bool central = pdsch_has_central_signals(5, l);
            if (central && kabs >= 22 * 12 && kabs < 28 * 12) continue;
            uses[pdsch_has_crs(l)]++;
        }
        for (int crs = 0; crs <= 1; crs++) {
            struct power_pair *pairs = crs ? table[rb].crs : table[rb].data;
            const int stride = crs ? 3 : 2;
            for (int i = 0; i < 12 / stride; i++) {
                int a = kabs + i * stride, b = a + stride - 1;
                if (crs && a % 3 == PCI % 3) a++;
                if (crs && b % 3 == PCI % 3) b--;
                /* Misma interpolacion por puerto que sfbc_fstd. */
                bool odd = i & 1;
                const int off = odd ? (PCI + 3) % 6 : PCI % 6;
                const cplxf *hx = odd ? control->h1 : control->h0;
                const cplxf *hy = odd ? g_h3 : g_h2;
                struct power_pair *p = &pairs[i];
                p->x = crs_interp(hx, off, a) + crs_interp(hx, off, b);
                p->y = crs_interp(hy, off, a) + crs_interp(hy, off, b);
                float xr = crealf(p->x), xi = cimagf(p->x);
                float yr = crealf(p->y), yi = cimagf(p->y);
                float power = xr * xr + xi * xi + yr * yr + yi * yi;
                if (!quality_finite(power) || power < 0.0f) return false;
                p->weight = power;
                total += power * uses[crs];
                count += uses[crs];
            }
        }
    }
    if (count <= 0 || count * 4 != E || !quality_finite(total)) return false;
    float mean = total / count;
    if (!quality_finite(mean) || mean <= 0.0f) return false;

    /* Preparar ambos brazos por igual antes de consumir el primer simbolo. */
    for (int rb = 0; rb < nprb; rb++) {
        for (int crs = 0; crs <= 1; crs++) {
            struct power_pair *pairs = crs ? table[rb].crs : table[rb].data;
            for (int i = 0; i < (crs ? 4 : 6); i++) {
                pairs[i].weight /= mean;
                if (!quality_finite(pairs[i].weight)) return false;
            }
        }
    }
    return true;
}

"""


PREPARE = r"""
    /* El asignador comprueba la capacidad. El mismo rewind libera FFT y tabla. */
    struct power_prb *table = NULL;
    if (pwr) {
        if (!FOUR_PORTS || pwr->b > 1 || E > UINT16_MAX || E % 4) {
            pusch_arena_rewind(mk);
            return -EINVAL;
        }
        table = pusch_arena_alloc(sizeof(*table) * nprb);
        if (!table || !power_prepare(table, control, rb_start, nprb, cfi, E)) {
            pusch_arena_rewind(mk);
            return table ? -EDOM : -ENOMEM;
        }
    }"""


PAIR = r"""if (pwr) {
                    /* El segundo tono pertenece al mismo grupo que el primero. */
                    const struct power_prb *prb = &table[sc / 12];
                    const struct power_pair *p = is_crs ? &prb->crs[(sc % 12) / 3]
                                                        : &prb->data[(sc % 12) / 2];
                    sfbc_soft(grid_at(grid, first), grid_at(grid, kabs), p->x, p->y, bits, true);
                    pair_weight = p->weight;
                } else """


FINISH = r"""
    if (pwr) {
        pwr->zero = gap->count[GAP_ZERO];
        pwr->clip = gap->count[GAP_CLIPPED];
        pwr->bits = kidx_in;
        /* Un error de calculo no debe pasar a la combinacion de parejas. */
        if (kidx_in != E || pair != E / 4 || gap->count[GAP_NONFINITE]) return -EDOM;
        pwr->applied = pwr->b;
    }"""


def transform(source):
    """Instrumenta TRACKED y rechaza fuentes incompatibles o ya preparadas."""
    start = 'static int pdsch_decode('
    end = '/* Subframe sync for a capture at any phase:'
    if 'struct power_row' in source or source.count(start) != 1 or source.count(end) != 1:
        raise ValueError('Expected a single TRACKED decoder without POWER')
    prefix, body = source.split(start)
    body, suffix = body.split(end)
    anchor = '    struct quality_row *quality = gap && subframe == 5 ? quality_current : NULL;'
    body = once(body, anchor, anchor + '\n    struct power_row *pwr = quality ? power_current : NULL;')
    anchor = 'pusch_arena_rewind(mk2);   /* free ref/sbuf before the RE-demap FFTs */'
    body = once(body, anchor, anchor + PREPARE)
    anchor = 'int nbits = 2;'
    body = once(body, anchor, anchor + '\n            float pair_weight = 1.0f;')
    anchor = 'if (FOUR_PORTS)\n\t\t\t\t\tsfbc_fstd('
    body = once(body, anchor, PAIR + anchor)
    anchor = 'while (rm_isdummy(jp, K_p, nrows, ndummy)) {'
    body = once(body, anchor, 'if (pwr && pwr->b) llr *= pair_weight;\n\t\t\t\t' + anchor)
    anchor = 'if (magnitude >= 0x7f800000U) gap->count[GAP_NONFINITE]++;'
    body = once(body, anchor, '''if (magnitude >= 0x7f800000U) {
                        gap->count[GAP_NONFINITE]++;
                        if (pwr) goto demap_done;
                    }''')
    anchor = 'pusch_arena_rewind(mk);   /* free dft/td/ref/sbuf/invh; wb persists */'
    body = once(body, anchor, anchor + FINISH)
    anchor = '\treturn result;'
    body = once(body, anchor, '    if (pwr && !quality->invalid && result >= 0) pwr->err = 0;\n' + anchor)

    # Marcar el grant antes del control de capacidad y conservar su brazo.
    anchor = '        control.gap = &block;'
    suffix = once(suffix, anchor, anchor + '''
        if (quality_current && power_current) power_current->err = 1;''')
    return prefix + DECL + HELPERS + start + body + end + suffix
