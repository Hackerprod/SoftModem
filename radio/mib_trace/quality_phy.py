# SPDX-License-Identifier: AGPL-3.0-or-later
"""Observe public SF5 grants in a staged decoder without changing its decisions."""
from make_gap import once


DECL = r"""
struct quality_row {
    int rb, nr, cfi, k, n0, n1, d0, d1, f01, f23, t01, angle, invalid;
};
extern struct quality_row *quality_current;
"""


HELPERS = r"""
/* The application owns the row only during the selected public decode. */
struct quality_row *quality_current = NULL;

struct quality_moments {
    float sum_abs, sum_sq;
    int n;
};
struct quality_pair {
    float re, im, left, right;
};

/* Retain binary32 checks even with finite math compiler assumptions. */
static bool quality_finite(float x)
{
    uint32_t raw;
    _Static_assert(sizeof(raw) == sizeof(x), "binary32");
    memcpy(&raw, &x, sizeof raw);
    return (raw & 0x7f800000U) != 0x7f800000U;
}

/* Round after pooling all terms. Limit numerical spill at the endpoints. */
static bool quality_unit(float x, int *out)
{
    if (!quality_finite(x)) return false;
    *out = x <= 0 ? 0 : x >= 1 ? 10000 : (int)lroundf(10000.0f * x);
    return true;
}

/* Normalized variance of component magnitudes before LLR scaling. */
static bool quality_dispersion(const struct quality_moments *m, int *out)
{
    if (m->n <= 0 || !quality_finite(m->sum_abs) ||
        !quality_finite(m->sum_sq) || m->sum_sq <= 0) return false;
    return quality_unit(1.0f - (m->sum_abs / m->n) * (m->sum_abs / m->sum_sq), out);
}

/* The right observation multiplies the conjugate of the left one. */
static inline void quality_add(struct quality_pair *p, cplxf a, cplxf b)
{
    float ar = crealf(a), ai = cimagf(a), br = crealf(b), bi = cimagf(b);
    p->re += ar * br + ai * bi;
    p->im += ar * bi - ai * br;
    p->left += ar * ar + ai * ai;
    p->right += br * br + bi * bi;
}

static bool quality_coherence(const struct quality_pair *p, int *out)
{
    if (!quality_finite(p->left) || !quality_finite(p->right) ||
        !quality_finite(p->re) || !quality_finite(p->im) ||
        p->left <= 0 || p->right <= 0) return false;
    float norm = sqrtf(p->left) * sqrtf(p->right);
    if (!quality_finite(norm) || norm <= 0) return false;
    return quality_unit(hypotf(p->re, p->im) / norm, out);
}

/* Reuse the current symbol seven grid and the unmodified control pilots.
 * Keep reference scratch local to this call. Each PRB owns two pilots. */
static __attribute__((noinline)) bool quality_pilots(struct quality_row *q,
        const struct dl_control_crs *control, const cplxf *grid)
{
    if (!FOUR_PORTS) return false;
    cplxf ref[NCRS];
    int k[NCRS];
    float buf[2 * (MAXPRB - NCRS / 2 + NCRS)];
    crs_ref(11, 0, 0, ref, k, buf);
    struct quality_pair f01 = {0}, f23 = {0}, t01 = {0};
    int first = 2 * q->rb, end = first + 2 * q->nr;
    for (int port = 0; port < 2; port++) {
        const cplxf *early = port ? control->h1 : control->h0;
        const cplxf *other = port ? g_h3 : g_h2;
        int shift = port ? (PCI + 3) % 6 - PCI % 6 : 0;
        for (int i = first; i < end; i++) {
            /* Never pair tones across DC or across a grant boundary. */
            if (i > first && i != NCRS / 2) {
                quality_add(&f01, early[i - 1], early[i]);
                quality_add(&f23, other[i - 1], other[i]);
            }
            cplxf late = grid_at(grid, k[i] + shift) * conjf(ref[i]);
            quality_add(&t01, early[i], late);
        }
    }
    if (!quality_coherence(&f01, &q->f01) || !quality_coherence(&f23, &q->f23) ||
        !quality_coherence(&t01, &q->t01) || (t01.re == 0 && t01.im == 0)) return false;
    float angle = atan2f(t01.im, t01.re);
    if (!quality_finite(angle)) return false;
    q->angle = (int)lroundf(1000.0f * angle);
    return true;
}

"""


BEGIN = r"""    struct gap_block *gap = control ? control->gap : NULL;
    struct quality_row *quality = gap && subframe == 5 ? quality_current : NULL;
    struct quality_moments slots[2] = {0};
    bool pilots_ok = false;
    /* Any early exit before the entire grant is observed remains invalid. */
    if (quality) *quality = (struct quality_row){
        .rb = rb_start, .nr = nprb, .cfi = cfi, .k = K, .invalid = 1
    };
"""

PILOTS = r"""        if (quality && l == 7) pilots_ok = quality_pilots(quality, control, grid);
"""

COMPONENT = r"""
                /* Count exactly the components consumed by the original loop. */
                if (quality) {
                    struct quality_moments *m = &slots[l >= 7];
                    float x = bits[bi];
                    m->sum_abs += fabsf(x);
                    m->sum_sq += x * x;
                    m->n++;
                }"""

FINISH = r"""    if (quality) {
        quality->n0 = slots[0].n;
        quality->n1 = slots[1].n;
        /* The demapper checks the tail. Also check the earlier control grid. */
        if (pilots_ok && (int64_t)start + offset[0] >= 0 &&
            !gap->count[GAP_TRUNCATED] && !gap->count[GAP_PARTIAL] &&
            !gap->count[GAP_NONFINITE] && quality->n0 + quality->n1 == E &&
            quality_dispersion(&slots[0], &quality->d0) &&
            quality_dispersion(&slots[1], &quality->d1)) quality->invalid = 0;
    }
"""


def transform(source):
    """Restrict all observation hooks to the staged PDSCH routine."""
    start = 'static int pdsch_decode('
    end = '/* Subframe sync for a capture at any phase:'
    if DECL in source or source.count(start) != 1 or source.count(end) != 1:
        raise ValueError('Expected a single uninstrumented PDSCH decoder')
    prefix, body = source.split(start)
    body, suffix = body.split(end)
    body = once(body, '\tstruct gap_block *gap = control ? control->gap : NULL;\n', '')
    anchor = '\tif (K <= 24 || K > 6144 || E <= 0'
    body = once(body, anchor, BEGIN + anchor)
    anchor = '\t\tint first = -1;'
    body = once(body, anchor, PILOTS + anchor)
    anchor = 'for (int bi=0; bi<nbits; bi++){'
    body = once(body, anchor, anchor + COMPONENT)
    anchor = '\tpusch_arena_rewind(mk);   /* free dft/td/ref/sbuf/invh; wb persists */'
    body = once(body, anchor, FINISH + anchor)
    return prefix + DECL + HELPERS + start + body + end + suffix
