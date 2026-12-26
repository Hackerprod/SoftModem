# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara dos predicciones de SI publica sobre las visitas reales del demapeo."""
import re

from make_gap import once
import late_phy
import quality_phy
import reuse_phy
import smooth_phy


DECL = r"""
struct late_row {
    uint16_t flags, n4, n8, n23, t23a, t23b, d8a, d8b, dra, drb;
};
struct sign_counts {
    uint16_t n, z, both, add, fix;
};
extern struct late_row *late_current;
extern struct sign_counts *sign_current;
"""


HELPERS = r"""
struct sign_counts *sign_current = NULL;
enum { SIGN_DONE = 16 };
_Static_assert(sizeof(struct sign_counts) == 5 * sizeof(uint16_t), "SIGN layout");
_Static_assert(16 % _Alignof(struct smooth_table) == 0 &&
               16 % _Alignof(struct late_work) == 0 &&
               16 % _Alignof(uint16_t) == 0, "SIGN arena alignment");

/* Los momentos se acumulan en orden de visita e incluyen los ceros. */
struct sign_scan {
    struct quality_moments d8[2], rep[2];
    int first, b8;
};

static inline void sign_add(struct quality_moments *m, float x)
{
    m->sum_abs += fabsf(x);
    m->sum_sq += x * x;
    m->n++;
}

/* Invertir el signo con el mismo factor binario del demapeo. Ambos ceros
 * valen cero. Se reserva el cuarto codigo para rechazar valores no finitos. */
static inline unsigned sign_ternary(float x, uint32_t factor)
{
    uint32_t word;
    memcpy(&word, &x, sizeof word);
    uint32_t magnitude = word & 0x7fffffffU;
    if (magnitude >= 0x7f800000U) return 3;
    return magnitude ? 1U + ((word ^ factor) >> 31) : 0;
}

/* La tabla guarda el ordinal mas uno en los 14 bits altos y el signo en
 * los dos bajos. Una segunda visita consume su entrada. Una tercera no
 * puede ser una primera porque el recorrido ya alcanzo el limite L. */
static inline bool sign_visit(struct sign_scan *scan, struct sign_counts *counts,
                              uint16_t *entry, int ordinal, int length,
                              float a, float b, float s)
{
    uint32_t factor;
    memcpy(&factor, &s, sizeof factor);
    if ((factor & 0x7fffffffU) != 0x3f800000U) return false;
    unsigned sa = sign_ternary(a, factor);
    if (sa == 3) return false;
    if (scan->b8) {
        if (!quality_finite(b)) return false;
        sign_add(&scan->d8[0], a);
        sign_add(&scan->d8[1], b);
    }
    uint16_t prior = *entry;
    if (!prior) {
        if (ordinal != scan->first || scan->first >= length) return false;
        scan->first++;
        *entry = (uint16_t)((scan->first << 2) | sa);
        return true;
    }
    if (!scan->b8 || scan->first != length || counts->n >= scan->b8 ||
        ordinal != length + counts->n || (prior >> 2) != counts->n + 1) return false;
    unsigned first = prior & 3U, sb = sign_ternary(b, factor);
    if (first == 3 || sb == 3) return false;
    *entry = 0;
    sign_add(&scan->rep[0], a);
    sign_add(&scan->rep[1], b);
    counts->n++;
    if (!first || !sa || !sb) counts->z++;
    else if (sa != first && sb != first) counts->both++;
    else if (sb != first) counts->add++;
    else if (sa != first) counts->fix++;
    return true;
}

/* No confundir un conjunto vacio o sin energia con dispersion perfecta. */
static bool sign_dispersion(const struct quality_moments pair[2], int expected,
                            uint16_t *a, uint16_t *b)
{
    int da, db;
    if (pair[0].n != expected || pair[1].n != expected ||
        !quality_dispersion(&pair[0], &da) || !quality_dispersion(&pair[1], &db))
        return false;
    *a = da;
    *b = db;
    return true;
}

"""


BEGIN = r"""
    struct late_row *late = gap && subframe == 5 ? late_current : NULL;
    struct sign_counts *counts = gap && subframe == 5 ? sign_current : NULL;
    struct sign_scan scan = {0};
    /* Solo la calibracion puede llegar con las dos filas ausentes y SMT crudo. */
    if (late || counts || (smt && smt->b)) {
        if (!late || !counts || !smt || smt->b != 1 || !smt->err ||
            (uintptr_t)late % _Alignof(struct late_row) ||
            (uintptr_t)counts % _Alignof(struct sign_counts) ||
            !(late->flags & LATE_ERR) || (late->flags & ~(LATE_B | LATE_PARITY | LATE_ERR)) ||
            late->n4 || late->n8 || late->n23 || late->t23a || late->t23b ||
            late->d8a || late->d8b || late->dra || late->drb ||
            counts->n || counts->z || counts->both || counts->add || counts->fix ||
            cfi < 1 || K % 8) return -EINVAL;
    }
"""


PREPARE = r"""
    /* Ncb incluye el relleno. Solo L componentes son posiciones utiles.
     * El asignador comprueba cada reserva sin salir de la arena original. */
    struct smooth_table *table = NULL;
    struct late_work *work = NULL;
    uint16_t *visits = NULL;
    const size_t table_bytes = sizeof *table + nprb * sizeof *table->prb;
    const size_t late_bytes = sizeof *work + nprb * sizeof *work->prb;
    const size_t visit_bytes = (size_t)Ncb * sizeof *visits;
    if (smt) {
        if (!FOUR_PORTS || smt->b > 1 || E > UINT16_MAX || E % 4 ||
            E != pdsch_qpsk_bits(subframe, cfi, rb_start, nprb) ||
            (late && (outlen > (UINT16_MAX >> 2) || E <= outlen || E > 2 * outlen ||
                      Ncb < outlen || Ncb != 3 * Kp_ || jp < 0 || jp >= Ncb))) {
            pusch_arena_rewind(mk);
            return -EINVAL;
        }
        table = pusch_arena_alloc(table_bytes);
        if (late && table) {
            work = pusch_arena_alloc(late_bytes);
            if (work) visits = pusch_arena_alloc(visit_bytes);
        }
        if (!table || (late && !visits)) {
            pusch_arena_rewind(mk);
            return -ENOMEM;
        }
        if (!smooth_prepare(table, control, quality, smt)) {
            if (late) batch_erase(table, table_bytes);
            pusch_arena_rewind(mk);
            return -EDOM;
        }
        if (visits) memset(visits, 0, visit_bytes);
    }
"""


REFRESH = r"""        /* Hasta incluir el simbolo siete hay una sola ruta. Separar los
         * momentos al observar el primer indice del simbolo ocho. */
        if (late && (l == 4 || l == 8)) {
            if (l == 8) {
                scan.b8 = kidx_in;
                if (scan.b8 != slots[0].n + 16 * nprb || scan.b8 != scan.first ||
                    E - outlen > scan.b8 || scan.b8 > outlen) goto demap_done;
                slots_b[0] = slots[0];
                slots_b[1] = slots[1];
            }
            if (!late_refresh(work, table, quality, late, grid, l)) goto demap_done;
        }
        /* QUAL conserva las referencias crudas y su angulo para TRACKED. */
        if (quality && l == 7)
            pilots_ok = quality_pilots(quality, control, grid,
                                       work ? work->h : table ? table->h : NULL, &t01_b);
"""


PAIR = r"""                    const struct smooth_pair *current = &p->b;
                    if (late && l >= 4) {
                        const struct late_prb *next = &work->prb[sc / 12];
                        current = is_crs ? &next->crs[(sc % 12) / 3]
                                         : &next->data[(sc % 12) / 2];
                    }
                    if (late && l < 8) {
                        smooth_soft(current, r0, r1, bits);
                    } else {
                        /* En calibracion se conserva el par original crudo y filtrado.
                         * Desde el simbolo ocho se comparan 10 y 11 sobre la misma FFT. */
                        smooth_soft(&p->a, r0, r1, bits);
                        smooth_soft(current, r0, r1, bits_b);
                        if (late ? (late->flags & LATE_B) : smt->b) active = bits_b;
                    }"""


VISIT = r"""                /* El jp real ya salto los huecos. Medir antes de cuantificar
                 * y antes de sumar en wb o de combinar con otra captura. */
                if (late && ((unsigned)jp >= (unsigned)Ncb ||
                    !sign_visit(&scan, counts, visits + jp, kidx_in, outlen,
                                bits[bi], l >= 8 ? bits_b[bi] : bits[bi], s))) goto demap_done;
"""


FINISH = r"""
    if (late) {
        if (!measured_b || quality->invalid || smt->d0 != quality->d0 ||
            !late->n4 || !late->n8 || !late->n23 ||
            scan.b8 != quality->n0 + 16 * nprb || scan.first != outlen ||
            counts->n != E - outlen || counts->z >= counts->n ||
            counts->z + counts->both + counts->add + counts->fix > counts->n ||
            !sign_dispersion(scan.d8, E - scan.b8, &late->d8a, &late->d8b) ||
            !sign_dispersion(scan.rep, counts->n, &late->dra, &late->drb)) return -EDOM;
    }"""


def _helpers():
    """Guardar 10 en el par crudo libre justo antes de renovar Y y la ganancia."""
    source = once(late_phy.HELPERS, '9 * sizeof(uint16_t)', '10 * sizeof(uint16_t)')
    for function in ('late_refresh', 'late_pairs'):
        anchor = f'bool {function}(struct late_work *w, const struct smooth_table *early,'
        source = once(source, anchor, anchor.replace('const struct', 'struct'))
    source = once(source, 'const struct smooth_dual *src', 'struct smooth_dual *src')
    return once(source, 'if (second) dst[j].y = sum;', '''if (second) {
                    /* El par 10 conserva X, Y y la ganancia del simbolo cuatro. */
                    src[j].a = dst[j];
                    dst[j].y = sum;
                }''') + HELPERS


def _demap(region):
    """Instrumentar el unico bucle de componentes con el factor ya generado."""
    if re.search(r'\b(?:return\b|goto\b|pusch_arena_)', region.replace('goto demap_done;', '')):
        raise ValueError('Unexpected exit or arena use during demapping')
    region = once(region, late_phy.REFRESH, REFRESH)
    region = once(region, 'float bits_b[4], bits_late[4], *active = bits;',
                  'float bits_b[4], *active = bits;')
    start = '                    smooth_soft(&p->a, r0, r1, bits);'
    finish = '                    if (smt->b) active = bits_b;'
    original = start + smooth_phy.PAIR.split(start)[1].split(finish)[0] + finish
    region = once(region, original + late_phy.PAIR, PAIR)
    component = once(smooth_phy.COMPONENT, 'if (smt) {', 'if (smt && (!late || l >= 8)) {')
    region = once(region, smooth_phy.COMPONENT + late_phy.COMPONENT, component)
    llr, = re.findall(r'^\t{4}float llr = -active\[bi\] \* s \* 20\.0f;[^\n]*\n', region, re.M)
    skip = ('\t\t\t\twhile (rm_isdummy(jp, K_p, nrows, ndummy)) {\n'
            '\t\t\t\t\tif (++jp == Ncb) jp = 0;\n\t\t\t\t}\n')
    region = once(region, llr + skip, skip + VISIT + llr)
    return once(region, '    if (work) batch_erase(work, late_bytes);', '''    if (late) {
        batch_erase(visits, visit_bytes);
        batch_erase(work, late_bytes);
        batch_erase(table, table_bytes);
    }''')


def transform(text):
    """Exigir el demapeo LATE activo de SI y conservar una unica salida turbo."""
    start = 'static int pdsch_decode('
    end = '/* Subframe sync for a capture at any phase:'
    required = (start, end, late_phy.DECL + late_phy.HELPERS, reuse_phy.ACTIVE_FFT,
                reuse_phy.ACTIVE_REG, quality_phy.COMPONENT, quality_phy.FINISH,
                'sib_pair_llr(demi, K, rv);', 'pdsch_turbo(gap, tdec, demi, K, out, crc_ok)',
                'float s = seqblk[seqpos++];', 'kidx_in++;', 'demap_done:;')
    if 'struct sign_counts' in text or any(text.count(marker) != 1 for marker in required):
        raise ValueError('Expected paired active LATE without SIGN')
    prefix, body = text.split(start)
    body, suffix = body.split(end)
    prefix = once(prefix, late_phy.DECL + late_phy.HELPERS, DECL + _helpers())
    prefix = once(prefix, late_phy._pilots(), smooth_phy._pilots())
    # Tras la calibracion no se usa la estimacion cruda para ecualizar.
    raw = '!smooth_channel(&pairs[i].a, raw[p], raw[p + 2], off, a, b)'
    prefix = once(prefix, raw, '(!row->b && ' + raw + ')')
    body = once(body, late_phy.BEGIN, BEGIN)
    prepare = smooth_phy.PREPARE + late_phy.PREPARE
    mark = '\tfor (int i=0;i<Ncb;i++) wb[i]=(int16_t)10000;'
    rewind = '\tpusch_arena_rewind(mk);   /* free dft/td/ref/sbuf/invh; wb persists */'
    before, rest = body.split(prepare)
    geometry, rest = rest.split(mark)
    region, after = rest.split(rewind)
    if not geometry.startswith(
            '\n\tint outlen = 3*(K+4);\n'
            '\tint nrows = ((outlen/3 - 1)/NCOLS_RM) + 1, K_p = nrows*NCOLS_RM, Ncb = 3*K_p;\n'
            '\tint ndummy = K_p - outlen/3; if (ndummy<0) ndummy=0;\n'
            '\tint jp = nrows * (24 * rv + 2);') or geometry.count('\n') != 5:
        raise ValueError('Unexpected circular buffer geometry')
    after = once(after, late_phy.FINISH, FINISH)
    after = once(after, 'late->flags = (late->flags & (LATE_B | LATE_PARITY)) |',
                 'late->flags = SIGN_DONE | (late->flags & (LATE_B | LATE_PARITY)) |')
    marker = '        if (late_current) late_current->flags |= LATE_ERR;'
    suffix = once(suffix, marker, '''        if (late_current && !((uintptr_t)late_current % _Alignof(struct late_row)))
            late_current->flags |= LATE_ERR;''')
    body = before + geometry + PREPARE + mark + _demap(region) + rewind + after
    return prefix + start + body + end + suffix
