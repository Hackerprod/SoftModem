# SPDX-License-Identifier: AGPL-3.0-or-later
"""Mide dos edades del canal en las mismas rejillas de SI publica de REUSE."""
import re

from make_gap import once
import reuse_phy
import smooth_phy


DECL = r"""
struct late_row {
    uint16_t flags, d0, d1, t01, t23a, t23b, n4, n8, n23;
};
extern struct late_row *late_current;
"""


HELPERS = r"""
/* Solo existe una fila durante la inspeccion publica posterior a calibracion. */
struct late_row *late_current = NULL;
enum { LATE_B = 1, LATE_APPLIED = 2, LATE_PARITY = 4, LATE_ERR = 8 };
static void batch_erase(void *data, size_t bytes);

struct late_prb {
    struct smooth_pair data[6], crs[4];
};

/* Una unica reserva acotada en la arena. Reutilizar los dos canales de 0 y 1
 * para 2 y 3 despues de medir T01. La tabla conserva las sumas de 0 y 1. */
struct late_work {
    cplxf h[2][NCRS], ref[NCRS];
    int k[NCRS];
    float buf[2 * (MAXPRB - NCRS / 2 + NCRS)];
    struct late_prb prb[];
};

_Static_assert(sizeof(struct late_row) == 9 * sizeof(uint16_t), "LATE layout");
_Static_assert(NUSED == 6 * NCRS && NCRS % 4 == 0 && NCRS / 2 == 50, "CRS grid");
_Static_assert(2 * NCRS <= UINT16_MAX, "LATE counters");

/* La referencia se genera una vez por simbolo. Cada puerto lee solo sus tonos. */
static inline cplxf late_pilot(const struct late_work *w, const cplxf *grid, int j, int shift)
{
    return grid_at(grid, w->k[j] + shift) * conjf(w->ref[j]);
}

/* Rechazar pilotos invalidos incluso cuando el brazo B no decide. */
static inline bool late_finite(cplxf h)
{
    return quality_finite(crealf(h)) && quality_finite(cimagf(h));
}

/* Actualizar solo la mitad modificada del par. Copiar Y de SMT en el simbolo
 * cuatro y conservar X en el ocho. Aplicar la interpolacion y ganancia de SMT. */
static bool late_pairs(struct late_work *w, const struct smooth_table *early,
                       const struct quality_row *q, bool second)
{
    for (int rb = 0; rb < q->nr; rb++) {
        const int base = 12 * (q->rb + rb);
        for (int crs = 0; crs <= 1; crs++) {
            const struct smooth_dual *src = crs ? early->prb[rb].crs : early->prb[rb].data;
            struct smooth_pair *dst = crs ? w->prb[rb].crs : w->prb[rb].data;
            const int stride = crs ? 3 : 2;
            for (int j = 0; j < 12 / stride; j++) {
                int a = base + j * stride, b = a + stride - 1;
                if (crs && a % 3 == PCI % 3) a++;
                if (crs && b % 3 == PCI % 3) b--;
                int p = j & 1, off = p ? (PCI + 3) % 6 : PCI % 6;
                cplxf sum = crs_interp(w->h[p], off, a) + crs_interp(w->h[p], off, b);
                if (second) dst[j].y = sum;
                else {
                    dst[j].x = sum;
                    dst[j].y = src[j].b.y;
                }
                if (!smooth_gain(&dst[j])) return false;
            }
        }
    }
    return true;
}

/* Los indices limitan el segmento dentro de la asignacion y de un lado de DC.
 * Si el tono tardio esta tres posiciones a la derecha del temprano del mismo
 * indice, el primer nodo interior tiene indice j mas uno. Si no, tiene j. */
static bool late_refresh(struct late_work *w, const struct smooth_table *early,
                         const struct quality_row *q, struct late_row *row,
                         const cplxf *grid, int symbol)
{
    const bool second = symbol == 8;
    const int first = 2 * q->rb, end = first + 2 * q->nr;
    const int u = PCI % 6, v = (PCI + 3) % 6;
    const int parity = !!(row->flags & LATE_PARITY);
    const int segments = 1 + (first < NCRS / 2 && end > NCRS / 2);
    const int expected4 = 4 * q->nr - 2 * segments;
    const int expected23 = 2 * (q->nr - segments);
    struct quality_pair a = {0}, b = {0};
    if (second && row->n4 != expected4) return false;
    if (second) crs_ref(11, 1, 1, w->ref, w->k, w->buf);
    else crs_ref(10, 4, 1, w->ref, w->k, w->buf);
    memcpy(w->h, early->h + (second ? 2 : 0), sizeof w->h);
    for (int p = 0; p < 2; p++) {
        const int shift = p ? u - v : 0;
        const int right = (p ? u : v) > (p ? v : u);
        cplxf *h = w->h[p];
        for (int lo = first, hi; lo < end; lo = hi) {
            hi = lo < NCRS / 2 && end > NCRS / 2 ? NCRS / 2 : end;
            if (!second) {
                cplxf left = late_pilot(w, grid, lo, shift);
                if (!late_finite(left)) return false;
                for (int j = lo; j + 1 < hi; j++) {
                    cplxf next = late_pilot(w, grid, j + 1, shift);
                    if (!late_finite(next)) return false;
                    int i = j + right;
                    h[i] = 0.5f * h[i] + 0.25f * (left + next);
                    left = next;
                    row->n4++;
                }
                continue;
            }

            /* Solo los extremos de cada intervalo forman el ajuste. El centro
             * reservado se lee despues para contrastar las dos predicciones. */
            int j = lo + parity;
            if (j + 2 >= hi) continue;
            cplxf left = late_pilot(w, grid, j, shift);
            if (!late_finite(left)) return false;
            for (; j + 2 < hi; j += 2) {
                cplxf next = late_pilot(w, grid, j + 2, shift);
                if (!late_finite(next)) return false;
                int i = j + right;
                cplxf pred_a = 0.5f * (h[i] + h[i + 1]);
                h[i] = 0.5f * h[i] + 0.125f * (3.0f * left + next);
                h[i + 1] = 0.5f * h[i + 1] + 0.125f * (left + 3.0f * next);
                row->n8 += 2;
                cplxf pred_b = 0.5f * (h[i] + h[i + 1]);
                cplxf held = late_pilot(w, grid, j + 1, shift);
                if (!late_finite(held)) return false;
                quality_add(&a, pred_a, held);
                quality_add(&b, pred_b, held);
                row->n23++;
                left = next;
            }
        }
    }
    if (row->n4 != expected4) return false;
    if (second) {
        int ta, tb;
        if (!expected23 || row->n23 != expected23 || row->n8 != 2 * expected23 ||
            !quality_coherence(&a, &ta) || !quality_coherence(&b, &tb)) return false;
        row->t23a = ta;
        row->t23b = tb;
    }
    return late_pairs(w, early, q, second);
}

"""

BEGIN = r"""
    struct late_row *late = gap && subframe == 5 ? late_current : NULL;
    struct quality_moments slots_late[2] = {0};
    int t01_late = -1;
    if (late && (!smt || smt->b != 1 || !(late->flags & LATE_ERR) ||
                 (late->flags & ~(LATE_B | LATE_PARITY | LATE_ERR)))) return -EINVAL;
"""


PREPARE = r"""
    /* La reserva sigue a SMT y solo vive hasta el final del demapeo. */
    struct late_work *work = NULL;
    const size_t late_bytes = sizeof *work + nprb * sizeof *work->prb;
    if (late) {
        work = pusch_arena_alloc(late_bytes);
        if (!work) {
            pusch_arena_rewind(mk);
            return -ENOMEM;
        }
    }"""


REFRESH = r"""        /* Antes de cuatro ambas decisiones son SMT. Copiar las sumas junto
         * con su denominador y procesar el resto sobre la misma FFT. */
        if (late && (l == 4 || l == 8)) {
            if (l == 4) slots_late[0] = slots_b[0];
            if (!late_refresh(work, table, quality, late, grid, l)) goto demap_done;
        }
        if (quality && l == 7)
            pilots_ok = quality_pilots(quality, control, grid, table ? table->h : NULL, &t01_b,
                                       work ? work->h : NULL, &t01_late);
"""


PAIR = r"""
                    if (late && l >= 4) {
                        const struct late_prb *next = &work->prb[sc / 12];
                        const struct smooth_pair *selected = is_crs ? &next->crs[(sc % 12) / 3]
                                                                   : &next->data[(sc % 12) / 2];
                        smooth_soft(selected, r0, r1, bits_late);
                        if (late->flags & LATE_B) active = bits_late;
                    }"""


COMPONENT = r"""
                /* Tambien observar B cuando A alimenta el demapeo. */
                if (late && l >= 4) {
                    struct quality_moments *m = &slots_late[l >= 7];
                    float x = bits_late[bi];
                    m->sum_abs += fabsf(x);
                    m->sum_sq += x * x;
                    m->n++;
                }"""


FINISH = r"""
    if (late) {
        int d0, d1;
        if (!measured_b || quality->invalid || t01_late < 0 ||
            !late->n4 || !late->n8 || !late->n23 ||
            slots_late[0].n != quality->n0 || slots_late[1].n != quality->n1 ||
            slots_late[0].n != smt->n0 || slots_late[1].n != smt->n1 ||
            slots_late[0].n + slots_late[1].n != E ||
            !quality_dispersion(&slots_late[0], &d0) ||
            !quality_dispersion(&slots_late[1], &d1)) return -EDOM;
        late->d0 = d0;
        late->d1 = d1;
        late->t01 = t01_late;
    }"""


def _pilots():
    """Medir T01 sobre el mismo piloto que QUAL y SMT sin incorporarlo al ajuste."""
    original = smooth_phy._pilots()
    anchor = 'const cplxf (*filtered)[NCRS], int *t01_b)'
    result = once(original, anchor, anchor[:-1] + ''',
        const cplxf (*updated)[NCRS], int *t01_late)''')
    anchor = '    struct quality_pair later_b = {0};'
    result = once(result, anchor, anchor + '\n    struct quality_pair newest = {0};')
    anchor = '            if (filtered) quality_add(&later_b, filtered[port][i], late);'
    result = once(result, anchor, anchor + '''
            if (updated) quality_add(&newest, updated[port][i], late);''')
    anchor = '    if (filtered && !quality_coherence(&later_b, t01_b)) *t01_b = -1;'
    return once(result, anchor, anchor + '''
    if (updated && !quality_coherence(&newest, t01_late)) *t01_late = -1;''')


def _shared_gain():
    """Compartir literalmente el calculo de ganancia de SMT con los pares tardios."""
    original = smooth_phy.HELPERS
    marker = '    float xr = crealf(p->x), xi = cimagf(p->x), yr = crealf(p->y), yi = cimagf(p->y);'
    _, tail = original.split(marker)
    gain = marker + tail.split('\n}', 1)[0]
    body = once(original, gain, '    return smooth_gain(p);')
    anchor = '/* Interpolar cada tono como en sfbc_fstd.'
    return once(body, anchor, '''/* Ganancia comun a los tres juegos de pares. */
static inline bool smooth_gain(struct smooth_pair *p)
{
''' + gain + '\n}\n\n' + anchor)


def transform(text):
    """Aceptar solo REUSE activo y acotar los cambios al PDSCH de SI publica."""
    start = 'static int pdsch_decode('
    end = '/* Subframe sync for a capture at any phase:'
    expected = (start, end, smooth_phy.DECL, reuse_phy.DECL, reuse_phy.ACTIVE_FFT,
                reuse_phy.ACTIVE_REG, 'sib_pair_llr(demi, K, rv);')
    if ('struct late_row' in text or 'struct replica_row' in text or
            any(text.count(marker) != 1 for marker in expected)):
        raise ValueError('Expected active REUSE over paired SMOOTH')
    prefix, body = text.split(start)
    body, suffix = body.split(end)
    prefix = once(prefix, smooth_phy._pilots(), _pilots())
    prefix = once(prefix, smooth_phy.HELPERS, _shared_gain())
    marker = '    bool measured_b = false;'
    body = once(body, marker, marker + BEGIN)

    # Impedir que un cambio en la fuente deje una reserva sin borrar.
    begin = smooth_phy.PREPARE
    finish = '\tpusch_arena_rewind(mk);   /* free dft/td/ref/sbuf/invh; wb persists */'
    if body.count(begin) != 1 or body.count(finish) != 1:
        raise ValueError('Expected a single SMT arena region')
    before, region = body.split(begin)
    region, after = region.split(finish)
    if re.search(r'\b(?:return\b|goto\b|pusch_arena_)', region.replace('goto demap_done;', '')):
        raise ValueError('Unexpected exit or arena use during demapping')
    marker = '''        if (quality && l == 7)
            pilots_ok = quality_pilots(quality, control, grid, table ? table->h : NULL, &t01_b);
'''
    region = once(region, marker, REFRESH)
    marker = 'float bits_b[4], *active = bits;'
    region = once(region, marker, 'float bits_b[4], bits_late[4], *active = bits;')
    marker = '                    if (smt->b) active = bits_b;'
    pair = once(smooth_phy.PAIR, marker, marker + PAIR)
    region = once(region, smooth_phy.PAIR, pair)
    region = once(region, smooth_phy.COMPONENT, smooth_phy.COMPONENT + COMPONENT)
    region += '    if (work) batch_erase(work, late_bytes);\n'
    after = once(after, smooth_phy.FINISH, smooth_phy.FINISH + FINISH)
    marker = '    if (smt && !quality->invalid && measured_b && result >= 0) smt->err = 0;'
    after = once(after, marker, marker + '''
    /* Un CRC negativo tambien es una observacion si el proceso termino. */
    if (late && !smt->err && result >= 0) {
        late->flags = (late->flags & (LATE_B | LATE_PARITY)) |
                      ((late->flags & LATE_B) ? LATE_APPLIED : 0);
    }''')
    marker = '        if (quality_current && smooth_current) smooth_current->err = 1;'
    suffix = once(suffix, marker, marker + '''
        if (late_current) late_current->flags |= LATE_ERR;''')
    body = before + begin + PREPARE + region + finish + after
    return prefix + DECL + HELPERS + start + body + end + suffix
