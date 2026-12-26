# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reserva todo s11 para medir las dos predicciones de SI publica."""
import epoch_phy
from make_gap import once


def fields(block):
    """Mantiene los anchos y el orden de EPOCH en ambos extremos."""
    for old, new in (('t11p', 't11a'), ('d11p', 'edge'),
                     ('n11', 'updates11'), ('nheld11', 'held11')):
        block = once(block, old, new)
    return block


DECL = fields(epoch_phy.DECL)


PREDICT = r"""
/* En once los canales y sus ganancias son de solo lectura. La prediccion de A
 * parte del control original y la de B de los nodos renovados en cuatro. */
static bool span_predict(struct epoch_work *w, const struct smooth_table *table,
                         const struct dl_control_crs *control, const struct quality_row *q,
                         struct late_row *row, struct epoch_counts *counts, const cplxf *grid)
{
    const int first = 2 * q->rb, end = first + 2 * q->nr;
    const int segments = 1 + (first < NCRS / 2 && end > NCRS / 2);
    const int u = PCI % 6, v = (PCI + 3) % 6;
    struct quality_pair a = {0}, b = {0};
    int held = 0, edge = 0, ta, tb;
    if (counts->updates11 || counts->held11 || row->edge ||
        row->n4 != 4 * q->nr - 2 * segments || row->n23 != 2 * (q->nr - segments) ||
        row->n8 != 2 * row->n23) return false;
    crs_ref(11, 4, 1, w->ref, w->k, w->buf);
    for (int p = 0; p < 2; p++) {
        const int shift = p ? u - v : 0;
        const int right = (p ? u : v) > (p ? v : u);
        const cplxf *raw = p ? control->h1 : control->h0;
        const cplxf *frozen = table->h[p];
        for (int lo = first, hi; lo < end; lo = hi) {
            hi = lo < NCRS / 2 && end > NCRS / 2 ? NCRS / 2 : end;
            for (int j = lo; j < hi; j++) {
                /* Acotar los dos indices al segmento sin atravesar DC. */
                const int i = j + right;
                const int left = i > lo ? i - 1 : lo;
                const int last = i < hi ? i : hi - 1;
                const cplxf pilot = epoch_pilot(w, grid, j, shift);
                if (!epoch_finite(pilot)) return false;
                quality_add(&a, 0.5f * (raw[left] + raw[last]), pilot);
                quality_add(&b, 0.5f * (frozen[left] + frozen[last]), pilot);
                edge += left == last;
                held++;
            }
        }
    }
    if (held != 4 * q->nr || held > UINT8_MAX || edge != 2 * segments ||
        edge > UINT16_MAX || !quality_coherence(&a, &ta) || !quality_coherence(&b, &tb))
        return false;
    row->t11a = ta;
    row->t11b = tb;
    row->edge = edge;
    counts->held11 = held;
    return true;
}
"""


def _helpers():
    """Conserva los calculos de cuatro y ocho y retira la copia de pares de P."""
    helpers = once(epoch_phy.HELPERS, '''    EPOCH_DONE = 16, EPOCH_PARITY11 = 32,
    EPOCH_PLAN = LATE_B | LATE_PARITY | EPOCH_PARITY11''',
                   '    EPOCH_DONE = 16, EPOCH_PLAN = LATE_B | LATE_PARITY')
    start = helpers.index('/* Los cuatro canales de SMT')
    end = helpers.index('struct epoch_work {', start)
    helpers = helpers[:start] + helpers[end:]
    helpers = once(helpers, '    struct epoch_prb previous[];\n', '')
    helpers = once(helpers, 'struct quality_moments a, p, b;', 'struct quality_moments a, b;')

    # Recalcular las ganancias solo al renovar la mitad del par que corresponde.
    start = helpers.index('/* Rehacer solo la mitad')
    end = helpers.index('struct smooth_table *table,', start)
    helpers = helpers[:start] + 'static bool epoch_pairs(' + helpers[end:]
    helpers = once(helpers, '            struct smooth_pair *prev = crs ? w->previous[rb].crs'
                   ' : w->previous[rb].data;\n', '')
    helpers = once(helpers, '                if (symbol == 11) prev[j] = *current;\n', '')
    start = helpers.index('/* En cuatro se usan todos los pilotos')
    end = helpers.index('static bool epoch_refresh(', start)
    helpers = helpers[:start] + '''/* Solo cuatro y ocho renuevan canales. En ocho la paridad
 * elige los pilotos reservados para comparar los puertos dos y tres. */
''' + helpers[end:]
    helpers = once(helpers, 'struct epoch_counts *counts, const cplxf *grid, int symbol)',
                   'const cplxf *grid, int symbol)')
    helpers = once(helpers, '(symbol == 11 ? EPOCH_PARITY11 : LATE_PARITY)', 'LATE_PARITY')
    helpers = once(helpers, '    else if (symbol == 11) crs_ref(11, 4, 1, w->ref, w->k, w->buf);\n', '')
    start = helpers.index('        if (symbol == 8) {\n            row->n8')
    end = helpers.index('/* Acumular cada componente', start)
    return helpers[:start] + '''        row->n8 = updates;
        row->n23 = reserved;
        row->t23a = t0;
        row->t23b = t1;
    }
    return epoch_pairs(table, q, symbol);
}
''' + PREDICT + '\n' + helpers[end:]


REFRESH = r"""        /* Verificar ambos recorridos antes del primer componente de once. */
        const bool in_tail = late && l >= 11;
        if (late && (l == 4 || l == 8)) {
            if (!epoch_refresh(work, table, quality, late, grid, l)) goto demap_done;
        } else if (late && l == 11) {
            tail.first = kidx_in;
            if (tail.first != slots[0].n + 80 * nprb ||
                tail.first != slots[0].n + slots[1].n ||
                tail.first != slots_b[0].n + slots_b[1].n ||
                !span_predict(work, table, control, quality, late, counts, grid)) goto demap_done;
        }
        /* El seguimiento conserva el angulo medido con el canal original. */
        if (quality && l == 7)
            pilots_ok = quality_pilots(quality, control, grid, table ? table->h : NULL, &t01_b);
"""


FINISH = r"""
    if (late) {
        int da, db;
        const int tail_count = tail.a.n;
        /* Contar tambien los ceros y comprobar la cola antes de reducir a octetos. */
        if (quality->invalid || !measured_b || !late->n4 || !late->n8 || !late->n23 ||
            counts->updates11 || counts->held11 != 4 * nprb || !late->edge ||
            tail.first != quality->n0 + 80 * nprb || tail.first + tail_count != kidx_in ||
            kidx_in != quality->n0 + quality->n1 || tail_count != 64 * nprb ||
            tail.b.n != tail_count || tail_count % 16 || tail_count / 16 > UINT8_MAX ||
            !quality_dispersion(&tail.a, &da) || !quality_dispersion(&tail.b, &db))
            return -EDOM;
        counts->tail16 = tail_count / 16;
        late->d11a = da;
        late->d11b = db;
    }"""


def transform(text):
    """Acepta solo una generacion EPOCH con decision unica y las dos mediciones."""
    required = (epoch_phy.CLEANUP, epoch_phy.CHECK, 'sib_pair_llr(demi, K, rv);',
                'float llr = -active[bi] * s * 20.0f;', 'kidx_in++;', 'demap_done:;',
                'pdsch_turbo(gap, tdec, demi, K, out, crc_ok)')
    if any(text.count(marker) != 1 for marker in required):
        raise ValueError('Se requiere un solo decodificador EPOCH de SI publica')
    text = once(text, epoch_phy.DECL + epoch_phy.HELPERS, DECL + _helpers())
    text = once(text, epoch_phy.BEGIN, fields(epoch_phy.BEGIN))
    prepare = once(epoch_phy.PREPARE, 'sizeof *work + nprb * sizeof *work->previous', 'sizeof *work')
    text = once(text, epoch_phy.PREPARE, prepare)
    text = once(text, epoch_phy.REFRESH, REFRESH)
    text = once(text, 'float bits_b[4], bits_p[4], *active = bits;',
                'float bits_b[4], *active = bits;')
    text = once(text, epoch_phy.PREVIOUS, '                    if (choose_b) active = bits_b;')
    component = once(epoch_phy.COMPONENT, '                    epoch_add(&tail.p, bits_p[bi]);\n', '')
    text = once(text, epoch_phy.COMPONENT, component)
    text = once(text, epoch_phy.FINISH, FINISH)
    obsolete = ('EPOCH_PARITY11', 'struct epoch_prb', 'bits_p[', 'tail.p.', 'work->previous',
                't11p', 'd11p', 'nheld11', 'counts->n11')
    if any(marker in text for marker in obsolete):
        raise ValueError('Queda una medicion de la tercera ruta de EPOCH')
    return text
