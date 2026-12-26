/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Acumuladores locales. No se almacena otra tabla ni se repite el demapeo. */
struct gain_state {
    int epochs, expected, seen, n;
    float mean, origin;
    double sum_g, sum_gg;
    float center, m2, mass, weighted_center, weighted_m2;
    bool varied;
};

/* Leer el canal B tras cada renovacion. Cada entrada se suma tantas veces
 * como se va a utilizar. Las multiplicidades son potencias de dos o cero.
 * El total en doble precision conserva una media plana incluso en los bordes. */
static bool gain_epoch(struct gain_state *s, struct gain_row *row,
                       const struct smooth_table *table, const struct quality_row *q,
                       int symbol, int pair, int components)
{
    if (pair != s->expected || s->seen != pair || components != 4 * pair ||
        s->epochs > 2 || symbol != (s->epochs == 0 ? q->cfi : 4 * s->epochs))
        return false;
    const int crs = !s->epochs ? (q->cfi == 1) : 2;
    const int ordinary = !s->epochs ? (q->cfi == 3 ? 1 : 2) : (s->epochs == 1 ? 2 : 4);
    double total = 0;
    int count = 0, omitted = 0;
    for (int rb = 0; rb < q->nr; rb++) {
        const struct smooth_prb *p = &table->prb[rb];
        bool skip = s->epochs == 1 && q->rb + rb >= 22 && q->rb + rb < 28;
        if (skip) omitted++;
        else {
            for (int j = 0; j < 6; j++) total += ordinary * (double)gain_power(&p->data[j].b);
            count += 6 * ordinary;
        }
        if (crs) {
            for (int j = 0; j < 4; j++) total += crs * (double)gain_power(&p->crs[j].b);
            count += 4 * crs;
        }
    }
    int per_rb = s->epochs == 2 ? 32 : s->epochs == 1 ? 20 :
                 q->cfi == 1 ? 16 : q->cfi == 2 ? 12 : 6;
    if (!count || count != per_rb * q->nr - 12 * omitted) return false;
    s->mean = (float)(total / count);
    if (!quality_finite(s->mean) || s->mean <= 0) return false;
    if (s->epochs == 0) row->initial = s->mean;
    if (s->epochs == 2) row->final = s->mean;
    s->expected += count;
    s->epochs++;
    return true;
}

/* Un grupo de cuatro tiene una sola potencia. Centrar primero respecto a la
 * primera magnitud evita restar cuadrados casi iguales. La fusion de Welford
 * usa el peso relativo por grupo y M2 en unidades de cuatro componentes. */
static void gain_tail(struct gain_state *s, struct gain_row *row,
                      float g, float weight, const float bits[4])
{
    if (g == 0) row->flags |= GAIN_NULL;
    s->sum_g += g;
    s->sum_gg += (double)g * g;
    float a = fabsf(bits[0]), b = fabsf(bits[1]), c = fabsf(bits[2]), d = fabsf(bits[3]);
    if (!s->n) s->origin = a;
    if (a != s->origin || b != a || c != a || d != a) s->varied = true;
    b -= a;
    c -= a;
    d -= a;
    float avg = (b + c + d) * 0.25f;
    b -= avg;
    c -= avg;
    d -= avg;
    float within = (avg * avg + b * b + c * c + d * d) * 0.25f;
    float group = (a - s->origin) + avg;
    float delta = group - s->center;
    s->n++;
    float step = delta / s->n;
    s->m2 += within + (s->n - 1) * step * delta;
    s->center += step;
    if (weight > 0) {
        float diff = group - s->weighted_center;
        float mass = s->mass + weight;
        float share = weight / mass;
        s->weighted_m2 += weight * within + (s->mass * share) * diff * diff;
        s->weighted_center += share * diff;
        s->mass = mass;
    }
}

/* Comparar antes del limite y del truncado. GAP seguira viendo una sola ruta. */
static inline float gain_quant(struct gain_row *row, float u, float weight, bool tail)
{
    const float w = u * weight;
    const float x = fabsf(u), y = fabsf(w);
    bool cu = x > 127.0f, cw = y > 127.0f, zu = x < 1.0f, zw = y < 1.0f;
    bool added = !zu && zw;
    if (!quality_finite(u) || !quality_finite(w)) row->flags |= GAIN_ERROR;
    row->zero_u += zu;
    row->clip_u += cu;
    row->zero_w += zw;
    row->clip_w += cw;
    row->added += added;
    if (tail) row->flags |= (cu ? GAIN_CLIP_U : 0) | (cw ? GAIN_CLIP_W : 0) |
                            (added ? GAIN_NEW : 0);
    return row->flags & GAIN_APPLIED ? w : u;
}

/* La proyeccion se toma del mismo acumulador que T11B antes de redondearlo. */
static bool gain_projection(struct gain_row *row, const struct quality_pair *p, int t)
{
    float norm = sqrtf(p->left) * sqrtf(p->right);
    if (!quality_finite(norm) || norm <= 0.0f) return false;
    float value = (p->re / norm) * 10000.0f;
    if (!quality_finite(value) || fabsf(value) >= 10000.5f) return false;
    long result = lroundf(value);
    if (result < -10000 || result > 10000 || result < -t - 1 || result > t + 1)
        return false;
    row->projection = (int16_t)result;
    return true;
}

/* Completar el calculo antes de la unica decision. Si falla un brazo se veta
 * el conjunto. La dispersion D nunca interviene en el calculo de R. */
static bool gain_complete(struct gain_state *s, struct gain_row *row,
                          const struct gap_block *gap, int nr, int components)
{
    bool applied = (row->flags & GAIN_APPLIED) != 0;
    if ((row->flags & (GAIN_ERROR | GAIN_PRESENT)) || s->epochs != 3 ||
        s->seen != s->expected || 4 * s->seen != components || s->n != 16 * nr ||
        gap->count[GAP_ZERO] != (applied ? row->zero_w : row->zero_u) ||
        gap->count[GAP_CLIPPED] != (applied ? row->clip_w : row->clip_u) ||
        !quality_finite((float)s->sum_g) || !quality_finite((float)s->sum_gg) ||
        s->sum_g <= 0 || s->sum_gg <= 0 ||
        !quality_finite(s->mass) || s->mass <= 0 ||
        !quality_finite(s->center) || !quality_finite(s->weighted_center) ||
        !quality_finite(s->m2) || s->m2 < 0 ||
        !quality_finite(s->weighted_m2) || s->weighted_m2 < 0) return false;
    double scaled = 10000.0 * s->sum_g * s->sum_g / (s->n * (double)s->sum_gg);
    double top = 10000.0 * (s->n - !!(row->flags & GAIN_NULL)) / s->n;
    if (scaled < 10000.0 / s->n - 0.05 || scaled > top + 0.05) return false;
    row->concentration = (uint16_t)lround(scaled);
    if (s->varied) {
        if (s->m2 <= 0) return false;
        double diff = (double)s->weighted_center - s->center;
        row->ratio = (float)((s->weighted_m2 + s->mass * diff * diff) / s->m2);
        if (!quality_finite(row->ratio) || row->ratio < 0 || row->ratio > s->n) return false;
        row->flags |= GAIN_DEFINED;
    } else if (s->m2 != 0 || s->weighted_m2 != 0) return false;
    row->flags |= GAIN_PRESENT;
    return true;
}
