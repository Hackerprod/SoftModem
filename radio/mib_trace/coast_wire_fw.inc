/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* La fila compacta excluye por construccion muestras, mensajes y punteros. */
enum {
    C1_COUNT = TWIN_SLOTS / 2, C1_BYTES = 72, C1_BODY = C1_BYTES - 4,
    C1_CHARS = C1_BYTES / 3 * 4
};
_Static_assert(C1_COUNT == 48 && 2 * C1_COUNT == TWIN_SLOTS && Y1_BODY == 101 &&
               C1_BODY == 8 + 2 * sizeof(struct coast_row) + 4 &&
               C1_BYTES % 3 == 0 && C1_CHARS == 96, "COAST formato C1");

static void coast_pack(uint8_t *out, const struct coast_row *r)
{
    const uint16_t values[] = {r->start, r->k, r->t01, r->t23, r->t11,
                               r->d0, r->d1, r->d11, r->clip_a, r->clip_b};
    const uint8_t flags[] = {r->rb, r->nr, r->cfi, r->rv, r->phase,
                             r->mask_a, r->mask_b, r->flags};
    _Static_assert(sizeof values == 20 && sizeof flags == 8, "COAST campos C1");
    for (unsigned k = 0; k < sizeof values / sizeof *values; k++)
        y1_le(out + 2 * k, values[k], 2);
    memcpy(out + sizeof values, flags, sizeof flags);
}

/* Al cierre solo quedan C1 e Y1. Repetir todas las comprobaciones observables. */
static bool coast_b_valid(const struct coast_row *r, unsigned code)
{
    const bool crc = code > 0 && code < TWIN_END;
    if (code > TWIN_END || r->mask_b > 7 ||
        !!(r->flags & COAST_PREFIX) != crc || !!(r->flags & COAST_UPER) != crc)
        return false;
    if (!code) return r->rv == UINT8_MAX && !r->k && !r->rb && !r->nr && !r->cfi &&
                      !r->t01 && !r->t23 && !r->t11 && !r->d0 && !r->d1 && !r->d11 && !r->clip_b;
    if (r->rv != join_rv(r->phase) || !r->nr || r->nr > 50 || r->rb > 50 - r->nr ||
        !r->cfi || r->cfi > 3 || r->mask_b != (1U << (r->cfi - 1)) ||
        r->k < 40 || r->k > TWIN_MAX_K || r->k % (r->k > 512 ? 16 : 8) ||
        r->t01 > 10000 || r->t23 > 10000 || r->t11 > 10000 ||
        r->d0 > 10000 || r->d1 > 10000 || r->d11 > 10000) return false;
    const int left = r->rb < 22 ? 22 : r->rb, hi = r->rb + r->nr;
    const int right = hi > 28 ? 28 : hi, center = right > left ? right - left : 0;
    const int first[] = {16, 12, 6};
    const int bits = 4 * ((first[r->cfi - 1] + 52) * r->nr - 12 * center);
    const int n = 3 * (r->k + 4);
    return r->clip_b <= bits && n + 16 <= TWIN_NCB &&
           3 * 32 * ((r->k + 4 + 31) / 32) <= TWIN_NCB &&
           ((bits + n - 1) / n) * 127 < 10000;
}

/* Y1 siempre corresponde a A. La calibracion conserva el contrato original. */
static bool coast_valid(int i, struct coast_history *history)
{
    const struct twin_storage *data = twin_data();
    const struct phase_row *ph = &phase_rows[i];
    const struct join_result *j = &join_rows[i];
    const struct quality_saved *q = &quality_rows[i];
    const struct smooth_row *m = &anchor_run->smooth[i];
    const bool cal = i < ANCHOR_CAL;
    const int phase = 2 * (phase_mode - 2) + 4 * (i & 1);
    const int t = cal ? 0 : i - ANCHOR_CAL;
    const unsigned state = cal ? data->calibration[i] : data->state[t];
    const unsigned a = state & 15U, b = state >> 4;
    /* Una deteccion real conserva su lugar aunque el turbo o una mascara fallen. */
    if (!ph->ok || ph->offset < 0 || ph->offset > 40 * us || ph->lock > 1) return false;
    const int nominal = (int)((8 * ph->offset + 62) / 125);
    const int start = nominal + ph->cp;
    struct coast_row expected = {0};
    if (!cal && !coast_start(i, nominal, start, ph->lock, history, &expected)) return false;
    if (!ph->work || ph->arm != phase_mode - 2 || ph->phase != phase ||
        ph->rv != (ph->grant ? join_rv(phase) : -1) || ph->veto ||
        ph->step != (i == 0 ? 0 : cal ? 2 : 6) || (i ? ph->dt <= 0 : ph->dt != 0) ||
        j->mix != cal || (j->used && (!cal || !(i & 1) || !ph->grant)) ||
        ph->grant != j->trust || ph->crc != ph->uper || ph->crc != j->accepted ||
        ph->grant != !!a || a > TWIN_END || ph->crc != (a && a < TWIN_END) ||
        (ph->grant && !coast_quality(i)) || (!ph->lock && ph->cp)) return false;
    if (cal) return !b && gain_valid(i, NULL) && (unsigned)start <= COAST_LAST;
    const struct coast_row *r = &anchor_run->coast[t];
    if (r->start != expected.start || r->phase != phase || r->mask_a > 7 ||
        (r->flags & (COAST_FIRST | COAST_IDENTITY | COAST_APPLIED | COAST_ERROR)) != expected.flags ||
        !coast_b_valid(r, b)) return false;
    const struct late_row *l = twin_read_late(i);
    if (a ? r->mask_a != (1U << (q->cfi - 1)) || r->clip_a > q->n0 + q->n1 - m->zero
          : r->clip_a != 0) return false;
    const bool same = start == r->start;
    const bool both = ph->crc && b && b < TWIN_END;
    const bool compare = (same && a) || both;
    if (!!(r->flags & COAST_COMPARE) != compare || !!(r->flags & COAST_SAME) != compare ||
        (both && r->k != q->k)) return false;
    if (same && (a != b || r->mask_a != r->mask_b || r->clip_a != r->clip_b ||
        r->k != q->k || r->rb != q->rb || r->nr != q->nr || r->cfi != q->cfi ||
        r->t01 != m->t01 || r->t23 != l->t23b || r->t11 != l->t11b ||
        r->d0 != m->d0 || r->d1 != m->d1 || r->d11 != l->d11b)) return false;
    const bool arena = (data->arena[t / 8] >> (t % 8)) & 1U;
    return (!a && !b) ? !arena : coast_origin(history, i, arena ? SOLO_ARENA : SOLO_OWN);
}
