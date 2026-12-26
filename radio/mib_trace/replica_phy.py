# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara repeticiones de componentes de SI publica en las dos ramas de SMOOTH."""
import re

from make_gap import once
import smooth_phy


DECL = r"""
struct replica_row {
    int16_t ra, rb;
    uint16_t ea, eb, da, db, za, zb, n, err;
};
extern struct replica_row *replica_current;
"""


HELPERS = r"""
/* Solo la inspeccion de SI publica presta una fila durante el demapeo. */
struct replica_row *replica_current = NULL;
static void batch_erase(void *data, size_t bytes);

struct replica_sample { float a, b; };
struct replica_arm {
    float xx, yy, xy, opposite;
    uint16_t d, z;
};
struct replica_work {
    uint16_t *visit;
    struct replica_sample *first;
    struct replica_arm a, b;
    int distinct, doubles;
};

/* Una vuelta completa contiene L indices utiles. Solo sus primeras E-L
 * componentes pueden reaparecer. Las dos reservas siguen a la tabla SMT. */
static int replica_begin(struct replica_work *w, int E, int L, int ncb)
{
    if (E <= L || E - L > L) return 1;
    if (L <= 0 || ncb < L || ncb >= UINT16_MAX) return 3;
    w->visit = pusch_arena_alloc(ncb * sizeof *w->visit);
    if (!w->visit) return 2;
    memset(w->visit, 0, ncb * sizeof *w->visit);
    w->first = pusch_arena_alloc((E - L) * sizeof *w->first);
    return w->first ? 0 : 2;
}

/* El signo se compara antes de redondear el producto. Una pareja con
 * cero sigue aportando energia al denominador de su rama. */
static inline void replica_add(struct replica_arm *m, float x, float y)
{
    float product = x * y;
    m->xx += x * x;
    m->yy += y * y;
    m->xy += product;
    if (x == 0.0f || y == 0.0f) m->z++;
    else if ((x < 0.0f) != (y < 0.0f)) {
        m->opposite += fabsf(product);
        m->d++;
    }
}

/* Cero indica indice nuevo. La primera visita guarda su ordinal mas uno.
 * La segunda exige el mismo jp y una vuelta exacta. Prohibir la tercera. */
static inline int replica_observe(struct replica_work *w, int jp, int ncb, int L,
                                  int repeats, int ordinal, float a, float b)
{
    if ((unsigned)jp >= (unsigned)ncb) return 3;
    if (!quality_finite(a) || !quality_finite(b)) return 4;
    uint16_t tag = w->visit[jp];
    if (tag == 0) {
        if (ordinal >= L || ordinal != w->distinct) return 3;
        w->visit[jp] = ordinal + 1;
        if (ordinal < repeats) w->first[ordinal] = (struct replica_sample){a, b};
        w->distinct++;
        return 0;
    }
    int index = tag - 1;
    if (tag == UINT16_MAX || index >= repeats || ordinal != L + index ||
        w->distinct != L || index != w->doubles) return 3;
    w->visit[jp] = UINT16_MAX;
    replica_add(&w->a, w->first[index].a, a);
    replica_add(&w->b, w->first[index].b, b);
    w->doubles++;
    return 0;
}

/* Comprobar los acumuladores y las dos normalizaciones antes de redondear. */
static bool replica_metric(const struct replica_arm *m, int n, int16_t *r, uint16_t *e)
{
    if (m->z >= n || m->d > n - m->z ||
        !quality_finite(m->xx) || !quality_finite(m->yy) ||
        !quality_finite(m->xy) || !quality_finite(m->opposite) ||
        m->xx <= 0.0f || m->yy <= 0.0f) return false;
    float norm = sqrtf(m->xx) * sqrtf(m->yy);
    float total = m->xx + m->yy;
    if (!quality_finite(norm) || norm <= 0.0f ||
        !quality_finite(total) || total <= 0.0f) return false;
    float rho = m->xy / norm;
    float energy = (m->opposite / total) * 4.0f;
    if (!quality_finite(rho) || !quality_finite(energy)) return false;
    *r = lroundf(10000.0f * fmaxf(-1.0f, fminf(1.0f, rho)));
    *e = lroundf(10000.0f * fminf(2.0f, energy));
    return true;
}

/* No publicar resultados parciales. Borrar las reservas propias aun si la
 * segunda fallo. La FFT, la tabla SMT y el buffer del decodificador son ajenos. */
static void replica_finish(struct replica_work *w, struct replica_row *row,
                           int status, int L, int repeats, int ncb)
{
    struct replica_row result = {0};
    if (!status && (w->distinct != L || w->doubles != repeats)) status = 3;
    if (!status && (!replica_metric(&w->a, w->doubles, &result.ra, &result.ea) ||
                    !replica_metric(&w->b, w->doubles, &result.rb, &result.eb))) status = 4;
    if (status) *row = (struct replica_row){.err = status};
    else {
        result.da = w->a.d;
        result.db = w->b.d;
        result.za = w->a.z;
        result.zb = w->b.z;
        result.n = w->doubles;
        *row = result;
    }
    if (w->first) batch_erase(w->first, repeats * sizeof *w->first);
    if (w->visit) batch_erase(w->visit, ncb * sizeof *w->visit);
    batch_erase(w, sizeof *w);
}

"""


BEGIN = r"""
    struct replica_row *rep = smt ? replica_current : NULL;
    struct replica_work replica = {0};
    int rep_status = rep ? replica_begin(&replica, E, outlen, Ncb) : 5;
"""


OBSERVE = r"""
                /* Reutilizar el signo consumido y el indice real tras los dummy. */
                if (!rep_status)
                    rep_status = replica_observe(&replica, jp, Ncb, outlen, E - outlen,
                                                 kidx_in, bits[bi] * s, bits_b[bi] * s);
"""


FINISH = r"""    if (rep) {
        if (!rep_status && gap->count[GAP_NONFINITE]) rep_status = 4;
        if (!rep_status && (kidx_in != E || pair != E / 4 ||
                            gap->count[GAP_PARTIAL] || gap->count[GAP_TRUNCATED]))
            rep_status = 5;
        replica_finish(&replica, rep, rep_status, outlen, E - outlen, Ncb);
    }
"""


def transform(source):
    """Acota el prestamo al unico demapeo de SI con QUAL y SMT activos."""
    start = 'static int pdsch_decode('
    end = '/* Subframe sync for a capture at any phase:'
    if ('struct replica_row' in source or source.count(start) != 1 or
            source.count(end) != 1 or source.count(smooth_phy.DECL) != 1):
        raise ValueError('Expected a single SMOOTH decoder without REPLICA')
    prefix, body = source.split(start)
    body, suffix = body.split(end)
    eraser = ('static void batch_erase(void *data, size_t bytes)\n{\n'
              '    volatile unsigned char *p = data;\n    while (bytes--) *p++ = 0;\n}')
    if (body.count(smooth_phy.PAIR) != 1 or body.count('sib_pair_llr(demi, K, rv);') != 1 or
            suffix.count(eraser) != 1):
        raise ValueError('Expected paired SMOOTH and the public SI eraser')
    # No puede quedar una salida entre el prestamo y el borrado de las dos reservas.
    begin = '\tint ndummy = K_p - outlen/3; if (ndummy<0) ndummy=0;'
    finish = '\tpusch_arena_rewind(mk);   /* free dft/td/ref/sbuf/invh; wb persists */'
    if body.count(begin) != 1 or body.count(finish) != 1:
        raise ValueError('Expected a single demapping region')
    before, region = body.split(begin)
    region, after = region.split(finish)
    if re.search(r'\b(?:return\b|goto\b|pusch_arena_)', region.replace('goto demap_done;', '')):
        raise ValueError('Unexpected exit or arena use during demapping')
    anchor = ('\t\t\t\twhile (rm_isdummy(jp, K_p, nrows, ndummy)) {\n'
              '\t\t\t\t\tif (++jp == Ncb) jp = 0;\n\t\t\t\t}')
    # El indice y el signo deben corresponder al mismo componente antes de cuantizar.
    markers = ('float s = seqblk[seqpos++];', anchor, 'int16_t lv=', 'demap_done:;')
    if any(region.count(m) != 1 for m in markers) or any(
            region.index(a) >= region.index(b) for a, b in zip(markers, markers[1:])):
        raise ValueError('Expected one sign, dummy skip and quantization in that order')
    region = once(region, anchor, anchor + OBSERVE)
    body = before + begin + BEGIN + region + FINISH + finish + after
    # Una asignacion rechazada antes de llegar al demapeo queda incompleta.
    marker = '        if (quality_current && smooth_current) smooth_current->err = 1;'
    suffix = once(suffix, marker, marker + '''
        if (quality_current && smooth_current && replica_current)
            *replica_current = (struct replica_row){.err = 5};''')
    return prefix + DECL + HELPERS + start + body + end + suffix
