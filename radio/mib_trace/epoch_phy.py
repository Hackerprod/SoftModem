# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara las edades de los pilotos en una sola pasada sobre la SI publica de LATE."""
import re

from make_gap import once
import late_phy
import quality_phy
import reuse_phy
import smooth_phy


DECL = r"""
struct late_row {
    uint16_t t23a, t23b, t11p, t11b, d11a, d11p, d11b;
    uint8_t flags, n4, n8, n23;
};
struct epoch_counts {
    uint8_t n11, nheld11, tail16;
};
extern struct late_row *late_current;
extern struct epoch_counts *epoch_current;
"""


HELPERS = r"""
/* Solo hay dos filas prestadas durante la inspeccion posterior a calibracion. */
struct late_row *late_current = NULL;
struct epoch_counts *epoch_current = NULL;
enum {
    LATE_B = 1, LATE_APPLIED = 2, LATE_PARITY = 4, LATE_ERR = 8,
    EPOCH_DONE = 16, EPOCH_PARITY11 = 32,
    EPOCH_PLAN = LATE_B | LATE_PARITY | EPOCH_PARITY11
};
static void batch_erase(void *data, size_t bytes);

/* Los cuatro canales de SMT evolucionan en su propia tabla. Solo hay que
 * guardar aparte los pares de P cuando se renuevan los de B en once. */
struct epoch_prb {
    struct smooth_pair data[6], crs[4];
};
struct epoch_work {
    cplxf ref[NCRS];
    int k[NCRS];
    float buf[2 * (MAXPRB - NCRS / 2 + NCRS)];
    struct epoch_prb previous[];
};
struct epoch_tail {
    struct quality_moments a, p, b;
    int first;
};

_Static_assert(sizeof(struct late_row) == 18 && sizeof(struct epoch_counts) == 3,
               "EPOCH layout");
_Static_assert(16 % _Alignof(struct smooth_table) == 0 &&
               16 % _Alignof(struct epoch_work) == 0, "EPOCH arena alignment");
_Static_assert(NSYM == 14 && NUSED == 6 * NCRS && NCRS == 100 && MAXPRB >= NCRS / 2,
               "EPOCH CRS grid");
_Static_assert(2 * NCRS <= UINT8_MAX && 10000 <= UINT16_MAX, "EPOCH counters");

/* La secuencia es comun a los dos puertos del simbolo. El desplazamiento
 * del segundo deja cada observacion dentro de su mismo grupo de seis tonos. */
static inline cplxf epoch_pilot(const struct epoch_work *w, const cplxf *grid, int j, int shift)
{
    return grid_at(grid, w->k[j] + shift) * conjf(w->ref[j]);
}

static inline bool epoch_finite(cplxf h)
{
    return quality_finite(crealf(h)) && quality_finite(cimagf(h));
}

/* Rehacer solo la mitad del par que cambio y su ganancia. Los pares crudos
 * permanecen intactos. Al copiar P tambien se conserva su ganancia anterior. */
static bool epoch_pairs(struct epoch_work *w, struct smooth_table *table,
                        const struct quality_row *q, int symbol)
{
    const int port = symbol == 8 ? 2 : 0;
    for (int rb = 0; rb < q->nr; rb++) {
        const int base = 12 * (q->rb + rb);
        for (int crs = 0; crs <= 1; crs++) {
            struct smooth_dual *pairs = crs ? table->prb[rb].crs : table->prb[rb].data;
            struct smooth_pair *prev = crs ? w->previous[rb].crs : w->previous[rb].data;
            const int stride = crs ? 3 : 2;
            for (int j = 0; j < 12 / stride; j++) {
                int a = base + j * stride, b = a + stride - 1;
                if (crs && a % 3 == PCI % 3) a++;
                if (crs && b % 3 == PCI % 3) b--;
                int p = j & 1, off = p ? (PCI + 3) % 6 : PCI % 6;
                const cplxf *h = table->h[port + p];
                cplxf sum = crs_interp(h, off, a) + crs_interp(h, off, b);
                struct smooth_pair *current = &pairs[j].b;
                if (symbol == 11) prev[j] = *current;
                if (symbol == 8) current->y = sum;
                else current->x = sum;
                if (!smooth_gain(current)) return false;
            }
        }
    }
    return true;
}

/* En cuatro se usan todos los pilotos de cada segmento. En ocho y once
 * los dos nodos interiores de cada intervalo son exclusivos del mismo.
 * Su media anterior en once sigue siendo la de cuatro. En ocho se compara
 * contra los canales crudos de A leidos directamente de los puertos 2 y 3. */
static bool epoch_refresh(struct epoch_work *w, struct smooth_table *table,
                          const struct quality_row *q, struct late_row *row,
                          struct epoch_counts *counts, const cplxf *grid, int symbol)
{
    const int first = 2 * q->rb, end = first + 2 * q->nr;
    const int segments = 1 + (first < NCRS / 2 && end > NCRS / 2);
    const int expected4 = 4 * q->nr - 2 * segments;
    const int expected_held = 2 * (q->nr - segments);
    const int parity = !!(row->flags & (symbol == 11 ? EPOCH_PARITY11 : LATE_PARITY));
    const int u = PCI % 6, v = (PCI + 3) % 6;
    struct quality_pair prior = {0}, renewed = {0};
    int updates = 0, reserved = 0;
    if (symbol == 4) crs_ref(10, 4, 1, w->ref, w->k, w->buf);
    else if (symbol == 8) crs_ref(11, 1, 1, w->ref, w->k, w->buf);
    else if (symbol == 11) crs_ref(11, 4, 1, w->ref, w->k, w->buf);
    else return false;
    for (int p = 0; p < 2; p++) {
        const int shift = p ? u - v : 0;
        const int right = (p ? u : v) > (p ? v : u);
        cplxf *h = table->h[(symbol == 8 ? 2 : 0) + p];
        const cplxf *before = symbol == 8 ? (p ? g_h3 : g_h2) : h;
        for (int lo = first, hi; lo < end; lo = hi) {
            hi = lo < NCRS / 2 && end > NCRS / 2 ? NCRS / 2 : end;
            const int step = symbol == 4 ? 1 : 2;
            int j = lo + (symbol == 4 ? 0 : parity);
            if (j + step >= hi) continue;
            cplxf left = epoch_pilot(w, grid, j, shift);
            if (!epoch_finite(left)) return false;
            for (; j + step < hi; j += step) {
                cplxf next = epoch_pilot(w, grid, j + step, shift);
                if (!epoch_finite(next)) return false;
                int i = j + right;
                if (symbol == 4) {
                    h[i] = 0.5f * h[i] + 0.25f * (left + next);
                } else {
                    cplxf pred = 0.5f * (before[i] + before[i + 1]);
                    h[i] = 0.5f * h[i] + 0.125f * (3.0f * left + next);
                    h[i + 1] = 0.5f * h[i + 1] + 0.125f * (left + 3.0f * next);
                    cplxf updated = 0.5f * (h[i] + h[i + 1]);
                    cplxf held = epoch_pilot(w, grid, j + 1, shift);
                    if (!epoch_finite(held)) return false;
                    quality_add(&prior, pred, held);
                    quality_add(&renewed, updated, held);
                    reserved++;
                }
                updates += step;
                left = next;
            }
        }
    }
    if (updates > UINT8_MAX || reserved > UINT8_MAX) return false;
    if (symbol == 4) {
        if (updates != expected4 || reserved) return false;
        row->n4 = updates;
    } else {
        int t0, t1;
        if (row->n4 != expected4 || !expected_held || reserved != expected_held ||
            updates != 2 * reserved || !quality_coherence(&prior, &t0) ||
            !quality_coherence(&renewed, &t1)) return false;
        if (symbol == 8) {
            row->n8 = updates;
            row->n23 = reserved;
            row->t23a = t0;
            row->t23b = t1;
        } else {
            if (row->n8 != updates || row->n23 != reserved) return false;
            counts->n11 = updates;
            counts->nheld11 = reserved;
            row->t11p = t0;
            row->t11b = t1;
        }
    }
    return epoch_pairs(w, table, q, symbol);
}

/* Acumular cada componente antes de escalar el LLR. Los ceros cuentan. */
static inline void epoch_add(struct quality_moments *m, float x)
{
    m->sum_abs += fabsf(x);
    m->sum_sq += x * x;
    m->n++;
}

"""


BEGIN = r"""
    struct late_row *late = gap && subframe == 5 ? late_current : NULL;
    struct epoch_counts *counts = gap && subframe == 5 ? epoch_current : NULL;
    struct epoch_tail tail = {0};
    /* Las filas nuevas llegan juntas y con el error marcado hasta el final.
     * La calibracion mantiene SMT en cero y decide con el canal original. */
    if (late || counts || (smt && smt->b)) {
        if (!late || !counts || !smt || smt->b != 1 || !smt->err ||
            (uintptr_t)late % _Alignof(struct late_row) ||
            (uintptr_t)counts % _Alignof(struct epoch_counts) ||
            !(late->flags & LATE_ERR) || (late->flags & ~(EPOCH_PLAN | LATE_ERR)) ||
            late->t23a || late->t23b || late->t11p || late->t11b ||
            late->d11a || late->d11p || late->d11b || late->n4 || late->n8 || late->n23 ||
            counts->n11 || counts->nheld11 || counts->tail16 ||
            cfi < 1 || K % 8 || (unsigned)PCI >= 504U) return -EINVAL;
    }
    const bool choose_b = late && (late->flags & LATE_B);
"""


PREPARE = r"""
    /* El asignador original comprueba cada reserva antes de escribir. Ambas
     * tablas se liberan juntas y no sobreviven a la etapa de demapeo. */
    struct smooth_table *table = NULL;
    struct epoch_work *work = NULL;
    const size_t table_bytes = sizeof *table + nprb * sizeof *table->prb;
    const size_t work_bytes = sizeof *work + nprb * sizeof *work->previous;
    if (smt) {
        if (!FOUR_PORTS || smt->b > 1 || E > UINT16_MAX || E % 4 ||
            E != pdsch_qpsk_bits(subframe, cfi, rb_start, nprb)) {
            pusch_arena_rewind(mk);
            return -EINVAL;
        }
        table = pusch_arena_alloc(table_bytes);
        if (table && late) work = pusch_arena_alloc(work_bytes);
        if (!table || (late && !work)) {
            pusch_arena_rewind(mk);
            return -ENOMEM;
        }
        if (!smooth_prepare(table, control, quality, smt)) {
            batch_erase(table, table_bytes);
            pusch_arena_rewind(mk);
            return -EDOM;
        }
    }"""


REFRESH = r"""        /* El inicio de once se observa antes de consumir su primer par.
         * Los simbolos siete y ocho tienen pilotos y nueve y diez no. */
        const bool in_tail = late && l >= 11;
        if (late && (l == 4 || l == 8 || l == 11)) {
            if (l == 11) {
                tail.first = kidx_in;
                if (tail.first != slots[0].n + 80 * nprb ||
                    tail.first != slots[0].n + slots[1].n ||
                    tail.first != slots_b[0].n + slots_b[1].n) goto demap_done;
            }
            if (!epoch_refresh(work, table, quality, late, counts, grid, l)) goto demap_done;
        }
        /* En siete la tabla conserva H01 de cuatro. QUAL mide contra los
         * pilotos crudos originales y proporciona el angulo de seguimiento. */
        if (quality && l == 7)
            pilots_ok = quality_pilots(quality, control, grid, table ? table->h : NULL, &t01_b);
"""


PREVIOUS = r"""                    /* P solo contribuye a la dispersion en la cola. */
                    if (in_tail) {
                        const struct epoch_prb *prev = &work->previous[sc / 12];
                        const struct smooth_pair *prior = is_crs ? &prev->crs[(sc % 12) / 3]
                                                                 : &prev->data[(sc % 12) / 2];
                        smooth_soft(prior, r0, r1, bits_p);
                    }
                    if (choose_b) active = bits_b;"""


COMPONENT = r"""
                if (in_tail) {
                    epoch_add(&tail.a, bits[bi]);
                    epoch_add(&tail.p, bits_p[bi]);
                    epoch_add(&tail.b, bits_b[bi]);
                }"""


CLEANUP = r"""    if (work) batch_erase(work, work_bytes);
    if (table) batch_erase(table, table_bytes);"""


CHECK = r"""
    /* Validar los conteos acumulados antes de reducirlos para SMT. */
    if (smt && ((unsigned)slots_b[0].n > UINT16_MAX || (unsigned)slots_b[1].n > UINT16_MAX ||
                gap->count[GAP_ZERO] > (unsigned)E)) return -EDOM;"""


FINISH = r"""
    if (late) {
        int da, dp, db;
        const int tail_count = tail.a.n;
        if (quality->invalid || !measured_b || !late->n4 || !late->n8 || !late->n23 ||
            late->n8 != counts->n11 || late->n23 != counts->nheld11 ||
            tail.first != quality->n0 + 80 * nprb || tail.first + tail_count != kidx_in ||
            kidx_in != quality->n0 + quality->n1 || tail_count != 64 * nprb ||
            tail.p.n != tail_count || tail.b.n != tail_count ||
            tail_count % 16 || tail_count / 16 > UINT8_MAX ||
            !quality_dispersion(&tail.a, &da) || !quality_dispersion(&tail.p, &dp) ||
            !quality_dispersion(&tail.b, &db)) return -EDOM;
        counts->tail16 = tail_count / 16;
        late->d11a = da;
        late->d11p = dp;
        late->d11b = db;
    }"""


def _demap(region):
    """Conserva dos juegos de componentes y calcula el tercero solo desde once."""
    if re.search(r'\b(?:return\b|goto\b|pusch_arena_)', region.replace('goto demap_done;', '')):
        raise ValueError('Unexpected exit or arena use during demapping')
    region = once(region, late_phy.REFRESH, REFRESH)
    region = once(region, 'float bits_b[4], bits_late[4], *active = bits;',
                  'float bits_b[4], bits_p[4], *active = bits;')
    marker = '                    if (smt->b) active = bits_b;'
    old = once(smooth_phy.PAIR, marker, marker + late_phy.PAIR)
    new = once(smooth_phy.PAIR, marker, PREVIOUS)
    region = once(region, old, new)
    region = once(region, smooth_phy.COMPONENT + late_phy.COMPONENT,
                  smooth_phy.COMPONENT + COMPONENT)
    return once(region, '    if (work) batch_erase(work, late_bytes);', CLEANUP)


def transform(text):
    """Exige LATE sobre REUSE activo y conserva una sola decision de SI publica."""
    start = 'static int pdsch_decode('
    end = '/* Subframe sync for a capture at any phase:'
    required = (start, end, late_phy.DECL + late_phy.HELPERS, late_phy._shared_gain(),
                reuse_phy.ACTIVE_FFT, reuse_phy.ACTIVE_REG, quality_phy.COMPONENT,
                quality_phy.FINISH, 'sib_pair_llr(demi, K, rv);',
                'pdsch_turbo(gap, tdec, demi, K, out, crc_ok)',
                'float llr = -active[bi] * s * 20.0f;', 'kidx_in++;', 'demap_done:;')
    if 'struct epoch_counts' in text or any(text.count(s) != 1 for s in required):
        raise ValueError('Expected paired active LATE without EPOCH')
    prefix, body = text.split(start)
    body, suffix = body.split(end)
    prefix = once(prefix, late_phy.DECL + late_phy.HELPERS, DECL + HELPERS)
    prefix = once(prefix, late_phy._pilots(), smooth_phy._pilots())
    body = once(body, late_phy.BEGIN, BEGIN)
    prepare = smooth_phy.PREPARE + late_phy.PREPARE
    rewind = '\tpusch_arena_rewind(mk);   /* free dft/td/ref/sbuf/invh; wb persists */'
    before, rest = body.split(prepare)
    region, after = rest.split(rewind)
    after = once(after, smooth_phy.FINISH + late_phy.FINISH, CHECK + smooth_phy.FINISH + FINISH)
    after = once(after, '''        late->flags = (late->flags & (LATE_B | LATE_PARITY)) |
                      ((late->flags & LATE_B) ? LATE_APPLIED : 0);''',
                 '''        late->flags = EPOCH_DONE | (late->flags & EPOCH_PLAN) |
                      (choose_b ? LATE_APPLIED : 0);''')
    marker = '        if (late_current) late_current->flags |= LATE_ERR;'
    suffix = once(suffix, marker, '''        if (late_current && !((uintptr_t)late_current % _Alignof(struct late_row)))
            late_current->flags |= LATE_ERR;''')
    body = before + PREPARE + _demap(region) + rewind + after
    return prefix + start + body + end + suffix
