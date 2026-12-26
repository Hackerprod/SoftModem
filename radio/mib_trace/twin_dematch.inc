/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Los dos acumuladores reciben una sola secuencia y un unico indice circular.
 * El mapeo sigue rm_isdummy y la permutacion de la fuente DUAL verificada. */
struct twin_rate {
    int16_t *wb, *other;
    int rows, kp, ncb, dummy, jp, n, e, seen;
    bool identity;
};
enum { TWIN_EMPTY = 10000, TWIN_TAIL = 16 };
_Static_assert(NCOLS_RM == 32 && TWIN_EMPTY < INT16_MAX, "TWIN circular");

/* Los largos estan en elementos. Evitar desbordar una direccion al sumarle n. */
static bool twin_disjoint(const int16_t *a, int n, const int16_t *b, int m)
{
    const uintptr_t p = (uintptr_t)a, q = (uintptr_t)b;
    return p <= q ? q - p >= n * sizeof *a : p - q >= m * sizeof *b;
}

/* Verificar la tabla real del turbo y la cota de repeticion tambien al calibrar.
 * No iniciar una escritura si alguna de las reservas no alcanza. */
static bool twin_prepare(struct twin_rate *r, int k, int e, int rv,
                         int16_t *wb, int capacity, int16_t *other, int room, bool identity)
{
    if (!r || !wb || (uintptr_t)wb % _Alignof(int16_t) ||
        k <= 24 || k > TWIN_MAX_K || k % 8 || (unsigned)rv > 3 ||
        e <= 0 || e > UINT16_MAX || e % 4 || (!other && (identity || room))) return false;
    const int index = srsran_cbsegm_cbindex(k);
    if (index < 0 || srsran_cbsegm_cbsize(index) != k) return false;
    const int n = 3 * (k + 4), rows = (k + 4 + NCOLS_RM - 1) / NCOLS_RM;
    const int kp = rows * NCOLS_RM, ncb = 3 * kp;
    if (((e + n - 1) / n) * 127 >= TWIN_EMPTY || ncb > TWIN_NCB ||
        ncb < n || capacity < ncb || capacity < n + TWIN_TAIL) return false;
    const int used = ncb > n + TWIN_TAIL ? ncb : n + TWIN_TAIL;
    if (other && ((uintptr_t)other % _Alignof(int16_t) || room < ncb ||
                  !twin_disjoint(wb, used, other, ncb))) return false;

    *r = (struct twin_rate){
        .wb = wb, .other = other, .rows = rows, .kp = kp, .ncb = ncb,
        .dummy = kp - (k + 4), .jp = rows * (24 * rv + 2),
        .n = n, .e = e, .identity = identity
    };
    for (int p = 0; p < ncb; p++) {
        wb[p] = TWIN_EMPTY;
        if (other) other[p] = TWIN_EMPTY;
    }
    return true;
}

/* El valor ya es finito. Aplicar el mismo limite y truncado que GAIN. */
static inline void twin_accumulate(int16_t *slot, float value)
{
    const int16_t v = (int16_t)(value > 127 ? 127 : value < -127 ? -127 : value);
    *slot = *slot == TWIN_EMPTY ? v : (int16_t)(*slot + v);
}

/* Medir ambas magnitudes incluso en identidad. GAP solo refleja la primaria.
 * Un no finito en cualquier rama veta el par antes de convertir a entero. */
static inline bool twin_push(struct twin_rate *r, struct gain_row *gain, struct gap_block *gap,
                             float u, float weight, bool tail)
{
    if (!r || !r->wb || !gap || r->seen >= r->e || !!gain != !!r->other) return false;
    float first = u, second = 0;
    if (gain) {
        first = gain_quant(gain, u, weight, tail);
        if (!quality_finite(weight) || weight < 0 || (gain->flags & GAIN_ERROR)) {
            gain->flags |= GAIN_ERROR;
            if (!quality_finite(first)) gap->count[GAP_NONFINITE]++;
            return false;
        }
        second = r->identity ? first : (gain->flags & GAIN_APPLIED) ? u : u * weight;
    }
    if (!quality_finite(first) || !quality_finite(second)) {
        if (gain) gain->flags |= GAIN_ERROR;
        if (!quality_finite(first)) gap->count[GAP_NONFINITE]++;
        return false;
    }
    if (fabsf(first) > 127.0f) gap->count[GAP_CLIPPED]++;
    else if (fabsf(first) < 1.0f) gap->count[GAP_ZERO]++;
    while (rm_isdummy(r->jp, r->kp, r->rows, r->dummy)) {
        if (++r->jp == r->ncb) r->jp = 0;
    }
    twin_accumulate(&r->wb[r->jp], first);
    if (r->other) twin_accumulate(&r->other[r->jp], second);
    if (++r->jp == r->ncb) r->jp = 0;
    r->seen++;
    return true;
}

/* Reutilizar demi solo despues de copiar el vector anterior a su destino.
 * El tercer flujo tiene el desplazamiento circular de una posicion. */
static bool twin_vector(const struct twin_rate *r, int16_t *src, int16_t *demi)
{
    int written = 0;
    for (int i = 0; i < r->n / 3; i++) {
        const int p = i + r->dummy;
        const int prev = (p ? p : r->kp) - 1;
        const int a = RMPERM[p % NCOLS_RM] * r->rows + p / NCOLS_RM;
        const int b = RMPERM[prev % NCOLS_RM] * r->rows + prev / NCOLS_RM;
        if ((unsigned)a >= (unsigned)r->kp || (unsigned)b >= (unsigned)r->kp) return false;
        const int indices[] = {a, r->kp + 2 * a, r->kp + 2 * b + 1};
        for (int stream = 0; stream < 3; stream++) {
            const int16_t v = src[indices[stream]];
            if (v != TWIN_EMPTY && (v <= -TWIN_EMPTY || v >= TWIN_EMPTY)) return false;
            demi[written++] = v == TWIN_EMPTY ? 0 : v;
        }
    }
    if (written != r->n) return false;
    memcpy(src, demi, written * sizeof *src);
    return true;
}

/* Los dieciseis ceros de la segunda entrada se agregan en solo_trial.
 * Comparar las entradas utiles antes de que ninguna pase por el turbo. */
static bool twin_unpack(struct twin_rate *r, int16_t *demi, int capacity, bool *equal)
{
    if (!r || !r->wb || !demi || !equal || (uintptr_t)demi % _Alignof(int16_t) ||
        r->seen != r->e || r->e <= 0 || r->n <= 0 || r->n > TWIN_NCB ||
        r->n % 3 || r->ncb < r->n || r->ncb > TWIN_NCB || r->ncb != 3 * r->kp ||
        r->kp != r->rows * NCOLS_RM || r->dummy != r->kp - r->n / 3 ||
        capacity < r->n + TWIN_TAIL) return false;
    const int used = r->ncb > r->n + TWIN_TAIL ? r->ncb : r->n + TWIN_TAIL;
    if (!twin_disjoint(demi, r->n + TWIN_TAIL, r->wb, used) ||
        (r->other && !twin_disjoint(demi, r->n + TWIN_TAIL, r->other, r->ncb)))
        return false;
    *equal = false;
    if (!twin_vector(r, r->wb, demi)) return false;
    memset(r->wb + r->n, 0, TWIN_TAIL * sizeof *r->wb);
    if (!r->other) return !r->identity;
    if (!twin_vector(r, r->other, demi)) return false;
    *equal = !memcmp(r->wb, r->other, r->n * sizeof *r->wb);
    return !r->identity || *equal;
}
