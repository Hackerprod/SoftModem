/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Comprobar antes de redondear y antes de convertir. Nunca saturar una medida. */
static bool angle_component(float value, float norm, int16_t *out)
{
    float scaled = (value / norm) * 10000.0f;
    if (!quality_finite(scaled) || scaled <= -10000.5f || scaled >= 10000.5f)
        return false;
    long v = lroundf(scaled);
    if (v < -10000 || v > 10000) return false;
    *out = (int16_t)v;
    return true;
}

/* Solo leer el acumulador de la ruta original. Un error es irreversible en la fila. */
static void angle_observe(struct angle_row *row, unsigned slot, const struct quality_pair *p)
{
    if (slot >= AG_PAIRS || (row->mask & (AG_ERROR | (1U << slot))) ||
        !quality_finite(p->left) || !quality_finite(p->right) ||
        !quality_finite(p->re) || !quality_finite(p->im) ||
        p->left <= 0 || p->right <= 0) {
        row->mask = AG_ERROR;
        return;
    }
    float norm = sqrtf(p->left) * sqrtf(p->right);
    int16_t x, y;
    if (!quality_finite(norm) || norm <= 0 ||
        !angle_component(p->re, norm, &x) || !angle_component(p->im, norm, &y)) {
        row->mask = AG_ERROR;
        return;
    }
    row->pq[2 * slot] = x;
    row->pq[2 * slot + 1] = y;
    row->mask |= 1U << slot;
}
