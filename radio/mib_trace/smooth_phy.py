# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara dos estimaciones de canal sobre una misma asignacion de SI publica."""
from make_gap import once
import quality_phy


DECL = r"""
struct smooth_row {
    uint16_t b, applied, err, n0, n1, d0, d1, t01, interior, zero;
};
extern struct smooth_row *smooth_current;
"""


HELPERS = r"""
/* Solo la inspeccion de SI presta una fila. Los canales viven en la arena. */
struct smooth_row *smooth_current = NULL;

static inline void sfbc_soft(cplxf r0, cplxf r1, cplxf x, cplxf y, float soft[4], bool normalize);

struct smooth_pair {
    cplxf x, y;
    float gain;
};
struct smooth_dual {
    struct smooth_pair a, b;
};
struct smooth_prb {
    struct smooth_dual data[6], crs[4];
};
struct smooth_table {
    cplxf h[4][NCRS];
    struct smooth_prb prb[];
};

/* Interpolar cada tono como en sfbc_fstd. Guardar la ganancia por separado
 * para aplicarla despues del filtro adaptado en el mismo orden que sfbc_soft. */
static inline bool smooth_channel(struct smooth_pair *p, const cplxf *hx, const cplxf *hy,
                                  int off, int a, int b)
{
    p->x = crs_interp(hx, off, a) + crs_interp(hx, off, b);
    p->y = crs_interp(hy, off, a) + crs_interp(hy, off, b);
    float xr = crealf(p->x), xi = cimagf(p->x), yr = crealf(p->y), yi = cimagf(p->y);
    float power = xr * xr + xi * xi + yr * yr + yi * yi;
    if (!quality_finite(power) || power < 0.0f) return false;
    p->gain = power > 1e-9f ? 2.0f / power : 0.0f;
    return true;
}

/* Cada puerto usa exclusivamente sus muestras originales. Los dos lados de
 * DC y los extremos de la asignacion conservan sus valores sin filtrar. */
static bool smooth_prepare(struct smooth_table *table, const struct dl_control_crs *control,
                           const struct quality_row *q, struct smooth_row *row)
{
    const cplxf *raw[4] = {control->h0, control->h1, g_h2, g_h3};
    const int first = 2 * q->rb, end = first + 2 * q->nr;
    _Static_assert(4 * NCRS <= UINT16_MAX, "Pilot count overflow");
    row->interior = 0;
    for (int p = 0; p < 4; p++) {
        const cplxf *h = raw[p];
        memcpy(table->h[p], h, sizeof table->h[p]);
        for (int i = first + 1; i + 1 < end; i++) {
            if (i == NCRS / 2 - 1 || i == NCRS / 2) continue;
            table->h[p][i] = (h[i - 1] + 2.0f * h[i] + h[i + 1]) * 0.25f;
            row->interior++;
        }
    }

    /* Cada PRB aporta seis pares sin CRS o cuatro con CRS. Ambos son pares
     * en cantidad y la exclusion central solo salta PRB completos. */
    for (int rb = 0; rb < q->nr; rb++) {
        const int base = 12 * (q->rb + rb);
        for (int crs = 0; crs <= 1; crs++) {
            struct smooth_dual *pairs = crs ? table->prb[rb].crs : table->prb[rb].data;
            const int stride = crs ? 3 : 2;
            for (int i = 0; i < 12 / stride; i++) {
                int a = base + i * stride, b = a + stride - 1;
                if (crs && a % 3 == PCI % 3) a++;
                if (crs && b % 3 == PCI % 3) b--;
                int p = i & 1, off = p ? (PCI + 3) % 6 : PCI % 6;
                if (!smooth_channel(&pairs[i].a, raw[p], raw[p + 2], off, a, b) ||
                    !smooth_channel(&pairs[i].b, table->h[p], table->h[p + 2], off, a, b))
                    return false;
            }
        }
    }
    return true;
}

/* Reutilizar exactamente el filtro SFBC de la fuente sin dividir por simbolo. */
static inline void smooth_soft(const struct smooth_pair *p, cplxf r0, cplxf r1, float bits[4])
{
    sfbc_soft(r0, r1, p->x, p->y, bits, false);
    for (int i = 0; i < 4; i++) bits[i] *= p->gain;
}

"""


PREPARE = r"""
    struct smooth_table *table = NULL;
    if (smt) {
        if (!FOUR_PORTS || smt->b > 1 || E > UINT16_MAX || E % 4 ||
            E != pdsch_qpsk_bits(subframe, cfi, rb_start, nprb)) {
            pusch_arena_rewind(mk);
            return -EINVAL;
        }
        /* El asignador comprueba el limite de 27 KiB incluyendo wb y FFT.
         * El mismo rewind libera los cuatro canales y ambas tablas. */
        table = pusch_arena_alloc(sizeof *table + nprb * sizeof *table->prb);
        if (!table || !smooth_prepare(table, control, quality, smt)) {
            pusch_arena_rewind(mk);
            return table ? -EDOM : -ENOMEM;
        }
    }"""


PAIR = r"""if (smt) {
                    const struct smooth_prb *prb = &table->prb[sc / 12];
                    const struct smooth_dual *p = is_crs ? &prb->crs[(sc % 12) / 3]
                                                         : &prb->data[(sc % 12) / 2];
                    cplxf r0 = grid_at(grid, first), r1 = grid_at(grid, kabs);
                    smooth_soft(&p->a, r0, r1, bits);
                    smooth_soft(&p->b, r0, r1, bits_b);
                    if (smt->b) active = bits_b;
                } else """


COMPONENT = r"""
                /* QUAL sigue usando bits de A incluso si B alimenta el demapeo. */
                if (smt) {
                    struct quality_moments *m = &slots_b[l >= 7];
                    float x = bits_b[bi];
                    m->sum_abs += fabsf(x);
                    m->sum_sq += x * x;
                    m->n++;
                }"""


FINISH = r"""
    if (smt) {
        smt->zero = gap->count[GAP_ZERO];
        smt->n0 = slots_b[0].n;
        smt->n1 = slots_b[1].n;
        if (kidx_in != E || pair != E / 4 || gap->count[GAP_NONFINITE]) return -EDOM;
        smt->applied = smt->b;
        int d0, d1;
        if (smt->n0 == quality->n0 && smt->n1 == quality->n1 && t01_b >= 0 &&
            quality_dispersion(&slots_b[0], &d0) && quality_dispersion(&slots_b[1], &d1)) {
            smt->d0 = d0;
            smt->d1 = d1;
            smt->t01 = t01_b;
            measured_b = true;
        }
    }"""


def _pilots():
    """Acumula T01 de B con la misma observacion tardia y conserva el angulo de A."""
    helpers = quality_phy.HELPERS
    anchor = 'const struct dl_control_crs *control, const cplxf *grid)'
    helpers = once(helpers, anchor, anchor[:-1] + ''',
        const cplxf (*filtered)[NCRS], int *t01_b)''')
    anchor = '    struct quality_pair f01 = {0}, f23 = {0}, t01 = {0};'
    helpers = once(helpers, anchor, anchor + '\n    struct quality_pair later_b = {0};')
    anchor = '            quality_add(&t01, early[i], late);'
    helpers = once(helpers, anchor, anchor + '''
            if (filtered) quality_add(&later_b, filtered[port][i], late);''')
    anchor = '    if (!quality_coherence(&f01, &q->f01)'
    return once(helpers, anchor, '''    if (filtered && !quality_coherence(&later_b, t01_b)) *t01_b = -1;
''' + anchor)


def transform(source):
    """Exige TRACKED con combinacion de SI y rechaza instrumentacion superpuesta."""
    start = 'static int pdsch_decode('
    end = '/* Subframe sync for a capture at any phase:'
    if ('struct smooth_row' in source or 'struct power_row' in source or
            source.count(start) != 1 or source.count(end) != 1):
        raise ValueError('Expected a single TRACKED decoder without SMOOTH or POWER')
    prefix, body = source.split(start)
    body, suffix = body.split(end)
    if body.count('        sib_pair_llr(demi, K, rv);') != 1:
        raise ValueError('Expected paired public SI')
    prefix = once(prefix, quality_phy.DECL + quality_phy.HELPERS, quality_phy.DECL + _pilots())
    body = once(body, quality_phy.BEGIN, quality_phy.BEGIN + '''    struct smooth_row *smt = quality ? smooth_current : NULL;
    struct quality_moments slots_b[2] = {0};
    int t01_b = -1;
    bool measured_b = false;
''')
    anchor = 'pusch_arena_rewind(mk2);   /* free ref/sbuf before the RE-demap FFTs */'
    body = once(body, anchor, anchor + PREPARE)
    body = once(body, quality_phy.PILOTS, '''        if (quality && l == 7)
            pilots_ok = quality_pilots(quality, control, grid, table ? table->h : NULL, &t01_b);
''')
    anchor = 'float bits[4];'
    body = once(body, anchor, anchor + '\n            float bits_b[4], *active = bits;')
    anchor = 'if (FOUR_PORTS)\n\t\t\t\t\tsfbc_fstd('
    body = once(body, anchor, PAIR + anchor)
    body = once(body, quality_phy.COMPONENT, quality_phy.COMPONENT + COMPONENT)
    body = once(body, 'float llr = -bits[bi] * s * 20.0f;', 'float llr = -active[bi] * s * 20.0f;')
    anchor = 'if (magnitude >= 0x7f800000U) gap->count[GAP_NONFINITE]++;'
    body = once(body, anchor, '''if (magnitude >= 0x7f800000U) {
                        gap->count[GAP_NONFINITE]++;
                        if (smt) goto demap_done;
                    }''')
    anchor = 'pusch_arena_rewind(mk);   /* free dft/td/ref/sbuf/invh; wb persists */'
    body = once(body, anchor, anchor + FINISH)
    anchor = '\treturn result;'
    body = once(body, anchor, '''    if (smt && !quality->invalid && measured_b && result >= 0) smt->err = 0;
''' + anchor)
    # Marcar incluso las asignaciones rechazadas antes de entrar en PDSCH.
    anchor = '        control.gap = &block;'
    suffix = once(suffix, anchor, anchor + '''
        if (quality_current && smooth_current) smooth_current->err = 1;''')
    return prefix + DECL + HELPERS + start + body + end + suffix
