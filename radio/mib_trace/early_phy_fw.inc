/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <limits.h>
static inline bool epoch_finite(cplxf h);
/* Estado de una sola lectura EARLY, sin guardar muestras ni salidas acumuladas. */
struct early_state {
    uint32_t digest;
    uint32_t pilot_digest;
    unsigned pilot_count;
    unsigned components;
    uint16_t de, dm, i04;
    bool active, treated, fault, ready, confirmed, changed, metrics;
};
static struct early_state early_current;

/* Abrir una lectura y rechazar una apertura anidada sin perder el fallo. */
void early_open(bool treated)
{
    if (early_current.active) {
        early_current.fault = true;
        return;
    }
    memset(&early_current, 0, sizeof early_current);
    early_current.active = true;
    early_current.treated = treated;
    early_current.digest = UINT32_C(2166136261);
}

static bool early_is_active(void) { return early_current.active; }
static bool early_is_treated(void) { return early_current.treated; }

/* Acumular valores binarios de forma estable en todas las arquitecturas. */
static void early_hash_u32(uint32_t value)
{
    for (unsigned i = 0; i < 4; i++) {
        early_current.digest ^= (uint8_t)(value >> (8U * i));
        early_current.digest *= UINT32_C(16777619);
    }
}

static bool early_hash_float(float value)
{
    uint32_t bits;
    if (!quality_finite(value)) return false;
    memcpy(&bits, &value, sizeof bits);
    early_hash_u32(bits);
    return true;
}

static bool early_hash_complex(cplxf value)
{
    return early_hash_float(crealf(value)) && early_hash_float(cimagf(value));
}

/* Cuantizar la dispersion con el mismo dominio que las metricas PRISM. */
static bool early_dispersion(const struct quality_moments *m, uint16_t *out)
{
    if (!m || !out || m->n <= 0 || !quality_finite(m->sum_abs) ||
        !quality_finite(m->sum_sq) || m->sum_sq <= 0.0f) return false;
    float value = 1.0f - (m->sum_abs / m->n) * (m->sum_abs / m->sum_sq);
    if (!quality_finite(value)) return false;
    if (value < 0.0f) value = 0.0f;
    if (value > 1.0f) value = 1.0f;
    *out = (uint16_t)lroundf(10000.0f * value);
    return true;
}

static void early_add(struct quality_moments *m, float value)
{
    if (!quality_finite(value)) {
        early_current.fault = true;
        return;
    }
    m->sum_abs += fabsf(value);
    m->sum_sq += value * value;
    m->n++;
}

/* Incluir la tabla inicial y las parejas antes de cualquier ajuste local. */
static bool early_hash_table(const struct smooth_table *table, const struct quality_row *q)
{
    if (!table || !q || q->nr < 1 || q->nr > 50) return false;
    for (int p = 0; p < 4; p++)
        for (int i = 0; i < NCRS; i++)
            if (!early_hash_complex(table->h[p][i])) return false;
    for (int rb = 0; rb < q->nr; rb++)
        for (int kind = 0; kind < 2; kind++) {
            const struct smooth_dual *pairs = kind ? table->prb[rb].crs : table->prb[rb].data;
            const int count = kind ? 4 : 6;
            for (int i = 0; i < count; i++) {
                const struct smooth_pair *values[2] = {&pairs[i].a, &pairs[i].b};
                for (int v = 0; v < 2; v++)
                    if (!early_hash_complex(values[v]->x) || !early_hash_complex(values[v]->y) ||
                        !early_hash_float(values[v]->gain)) return false;
            }
        }
    return true;
}

static bool early_window(int n, int start, int offset)
{
    if (n <= 0 || offset < 0) return false;
    int64_t first = (int64_t)start + offset;
    int64_t last = first + NFFT - 1;
    return first >= 0 && last >= first &&
           last * RS_DOWN <= (int64_t)(n - 1) * RS_UP;
}

/* Extender una huella local sin modificar el testigo de entradas. */
static uint32_t early_mix(uint32_t hash, uint32_t value)
{
    for (unsigned i = 0; i < 4; i++) {
        hash ^= (uint8_t)(value >> (8U * i));
        hash *= UINT32_C(16777619);
    }
    return hash;
}

static uint32_t early_pilot_mix(uint32_t hash, cplxf sample)
{
    uint32_t re, im;
    float real = crealf(sample), imag = cimagf(sample);
    memcpy(&re, &real, sizeof re);
    memcpy(&im, &imag, sizeof im);
    return early_mix(early_mix(hash, re), im);
}

/* Capturar s4 con la misma ruta y la misma ventana que el demapeo principal. */
static bool early_prepare(const uint32_t *words, int n, int start,
                          const struct dl_control_crs *control, const struct quality_row *q,
                          const struct smooth_table *table, struct epoch_work *work, cplxf *td)
{
    if (!early_current.active || early_current.fault || early_current.ready || !words ||
        !control || !q || !table || !work || !td || q->rb < 0 || q->nr < 1 ||
        q->rb + q->nr > 50) {
        early_current.fault = true;
        return false;
    }
    int offsets[NSYM];
    sym_offsets(offsets);
    if (!early_window(n, start, offsets[4])) {
        early_current.fault = true;
        return false;
    }
    const int cached = 4 - control->first_cached_symbol;
    const cplxf *grid = cached >= 0 && cached < 2 ? control->data[cached] : NULL;
    if (!grid) {
        demod_full_symbol(words, n, start, 4, td, true);
        grid = td;
    }
    crs_ref(10, 4, 1, work->ref, work->k, work->buf);
    const int v = (PCI + 3) % 6;
    for (int i = 0; i < NCRS; i++)
        if (work->k[i] != 6 * i + v) {
            early_current.fault = true;
            return false;
        }
    const int u = PCI % 6;
    uint32_t pilot_hash = UINT32_C(2166136261);
    for (int p = 0; p < 2; p++) {
        const int shift = p ? u - v : 0;
        for (int i = 0; i < NCRS; i++) {
            int k = 6 * i + v + shift;
            if (k < 0 || k >= NUSED) {
                early_current.fault = true;
                return false;
            }
            work->samples[p][i] = grid_at(grid, k) * conjf(work->ref[i]);
            if (!epoch_finite(work->samples[p][i])) {
                early_current.fault = true;
                return false;
            }
            pilot_hash = early_pilot_mix(pilot_hash, work->samples[p][i]);
            early_current.pilot_count++;
        }
    }
    early_current.pilot_digest = pilot_hash;
    double numerator = 0.0, denominator = 0.0;
    unsigned supported = 0;
    const int first_sc = 12 * q->rb, end_sc = 12 * (q->rb + q->nr);
    for (int p = 0; p < 2; p++) {
        cplxf corrections[NCRS];
        uint8_t valid[NCRS] = {0};
        const int target_shift = p ? v : u;
        const int pilot_shift = p ? u : v;
        for (int i = 0; i < NCRS; i++) {
            const int target = 6 * i + target_shift;
            if (target < first_sc || target >= end_sc) continue;
            int j = (target - pilot_shift) / 6;
            if (target <= pilot_shift + 6 * j) j--;
            if (j < 0 || j + 1 >= NCRS) continue;
            const int left = pilot_shift + 6 * j, right = left + 6;
            if (!(left < target && target < right) || left < first_sc || right >= end_sc ||
                (left < NUSED / 2) != (target < NUSED / 2) ||
                (right < NUSED / 2) != (target < NUSED / 2)) continue;
            cplxf aligned = 0.5f * (work->samples[p][j] + work->samples[p][j + 1]);
            cplxf base = table->h[p][i];
            cplxf delta = aligned - base;
            if (!epoch_finite(aligned) || !epoch_finite(base) || !epoch_finite(delta)) goto fail;
            corrections[i] = delta;
            valid[i] = 1;
            double ar = crealf(aligned), ai = cimagf(aligned);
            double br = crealf(base), bi = cimagf(base);
            double dr = ar - br, di = ai - bi;
            numerator += dr * dr + di * di;
            denominator += 2.0 * (ar * ar + ai * ai + br * br + bi * bi);
            supported++;
        }
        for (int i = 0; i < NCRS; i++) {
            int target = 6 * i + target_shift;
            if (target >= first_sc && target < end_sc)
                work->samples[p][i] = valid[i] ? corrections[i] : CMPLXF(0.0f, 0.0f);
            else
                work->samples[p][i] = CMPLXF(0.0f, 0.0f);
        }
    }
    if (!supported || !(denominator > 0.0) || !isfinite(numerator) || !isfinite(denominator)) goto fail;
    double i04 = 10000.0 * numerator / denominator;
    if (!isfinite(i04) || i04 < 0.0 || i04 > 10000.0001) goto fail;
    if (i04 > 10000.0) i04 = 10000.0;
    early_current.i04 = (uint16_t)lround(i04);
    if (!early_hash_table(table, q)) {
        early_current.fault = true;
        return false;
    }
    early_current.ready = true;
    return true;
fail:
    early_current.fault = true;
    return false;
}

/* Comparar pilotos s4 y formar residuales soportados sin cruzar DC. */
static bool early_confirm(struct epoch_work *work, const struct quality_row *q,
                          const struct smooth_table *table, const cplxf *grid)
{
    if (!early_current.active || !early_current.ready || early_current.confirmed ||
        !work || !q || !table || !grid) goto fail;
    crs_ref(10, 4, 1, work->ref, work->k, work->buf);
    const int v = (PCI + 3) % 6, u = PCI % 6;
    for (int i = 0; i < NCRS; i++)
        if (work->k[i] != 6 * i + v) goto fail;
    uint32_t pilot_hash = UINT32_C(2166136261);
    unsigned pilot_count = 0;
    for (int p = 0; p < 2; p++) {
        const int shift = p ? u - v : 0;
        for (int i = 0; i < NCRS; i++) {
            cplxf current = grid_at(grid, work->k[i] + shift) * conjf(work->ref[i]);
            if (!epoch_finite(current)) goto fail;
            pilot_hash = early_pilot_mix(pilot_hash, current);
            pilot_count++;
        }
    }
    if (pilot_hash != early_current.pilot_digest || pilot_count != early_current.pilot_count) goto fail;
    early_current.confirmed = true;
    return true;
fail:
    early_current.fault = true;
    return false;
}

/* Interpolar un residual solo entre nodos soportados del mismo segmento. */
static bool early_delta(const struct epoch_work *work, const struct quality_row *q,
                        int port, int tone, cplxf *out)
{
    if (!work || !q || !out || (unsigned)port >= 2 || tone < 0 || tone >= NUSED) return false;
    if (tone < 12 * q->rb || tone >= 12 * (q->rb + q->nr)) return false;
    *out = CMPLXF(0.0f, 0.0f);
    const int target_shift = port ? (PCI + 3) % 6 : PCI % 6;
    int i = (tone - target_shift) / 6;
    if (tone < target_shift) i = -1;
    if (i >= 0 && i < NCRS && tone == 6 * i + target_shift) {
        if (6 * i + target_shift >= 12 * q->rb && 6 * i + target_shift < 12 * (q->rb + q->nr))
            *out = work->samples[port][i];
        return true;
    }
    int hi = i + 1;
    if (i < 0 || hi >= NCRS) return true;
    const int a = 6 * i + target_shift, b = 6 * hi + target_shift;
    if (a < 12 * q->rb || b >= 12 * (q->rb + q->nr) ||
        (a < NUSED / 2) != (tone < NUSED / 2) ||
        (b < NUSED / 2) != (tone < NUSED / 2)) return true;
    float ratio = (float)(tone - a) / (float)(b - a);
    *out = work->samples[port][i] * (1.0f - ratio) + work->samples[port][hi] * ratio;
    return epoch_finite(*out);
}

/* Registrar entradas no ponderadas y el peso W despues de calcularlo. */
static bool early_digest_pair(const struct smooth_dual *pair, cplxf r0, cplxf r1,
                              float weight, const float bits[4])
{
    if (!pair || !early_current.active || !early_current.confirmed ||
        !early_hash_complex(r0) || !early_hash_complex(r1) ||
        !early_hash_complex(pair->b.x) || !early_hash_complex(pair->b.y) ||
        !early_hash_float(pair->b.gain) || !early_hash_float(weight)) return false;
    if (!bits) return false;
    for (int i = 0; i < 4; i++) if (!early_hash_float(bits[i])) return false;
    if (early_current.components > UINT_MAX - 4U) return false;
    early_current.components += 4;
    return true;
}

/* Calcular los componentes exactos de un tramo con el mapa original de RE. */
static unsigned early_expected_components(int subframe, const struct quality_row *q,
                                          int first, int last)
{
    unsigned count = 0;
    const int center_first = q->rb > 22 ? q->rb : 22;
    const int end_rb = q->rb + q->nr;
    const int center_last = end_rb < 28 ? end_rb : 28;
    const int center = center_last > center_first ? center_last - center_first : 0;
    for (int symbol = first; symbol <= last; symbol++) {
        int mapped = q->nr - (pdsch_has_central_signals(subframe, symbol) ? center : 0);
        count += 2U * (unsigned)mapped * (unsigned)(pdsch_has_crs(symbol) ? 8 : 12);
    }
    return count;
}

/* Guardar De y Dm tras ecualizar y validar todos los denominadores. */
static void early_finish_metrics(const struct quality_moments *de,
                                 const struct quality_moments *dm,
                                 int subframe, const struct quality_row *q)
{
    if (!q || q->nr < 1 || q->cfi < 1 || q->cfi > 3 ||
        de->n != (int)early_expected_components(subframe, q, q->cfi, 3) ||
        dm->n != (int)early_expected_components(subframe, q, 4, 6) ||
        early_current.components != early_expected_components(subframe, q, 4, 13)) {
        early_current.fault = true;
        return;
    }
    early_current.metrics = early_dispersion(de, &early_current.de) &&
                            early_dispersion(dm, &early_current.dm);
    if (!early_current.metrics) early_current.fault = true;
}

/* Cerrar con B0..B3 y borrar todo el estado temporal. */
bool early_close(struct early_witness *result, bool grant)
{
    if (!result) return false;
    memset(result, 0, sizeof *result);
    if (!early_current.active) return false;
    if (!grant) {
        result->status = 0;
        bool valid = !early_current.fault;
        memset(&early_current, 0, sizeof early_current);
        return valid;
    }
    bool valid = !early_current.fault && early_current.ready &&
                 early_current.confirmed && early_current.metrics &&
                 early_current.components > 0;
    if (valid) {
        result->digest = early_current.digest;
        result->components = early_current.components;
        result->de = early_current.de;
        result->dm = early_current.dm;
        result->i04 = early_current.i04;
        result->status = early_current.treated ?
                         (early_current.changed ? 3U : 2U) : 1U;
    }
    memset(&early_current, 0, sizeof early_current);
    return valid;
}
