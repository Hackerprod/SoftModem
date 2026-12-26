/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Cada barrido tiene su propio historial. La calibracion solo aporta el origen. */
struct coast_history {
    int delta;
    bool seen, owned;
    enum solo_origin previous;
};

/* Usar primero la deteccion anterior. Un delta cero sigue siendo una deteccion. */
static bool coast_start(int i, int nominal, int cp, bool locked,
                        struct coast_history *history, struct coast_row *row)
{
    if (i < ANCHOR_CAL || i >= PHASE_CAPACITY || !history || !row ||
        (unsigned)join_inverse > 1 || (phase_mode != 2 && phase_mode != 3)) return false;
    const bool identity = twin_control(i), apply = !locked && history->seen && !identity;
    const int64_t start = apply ? (int64_t)nominal + history->delta : cp;
    const int64_t delta = (int64_t)cp - nominal;
    *row = (struct coast_row){
        .start = start < 0 || start > UINT16_MAX ? UINT16_MAX : (uint16_t)start,
        .rv = UINT8_MAX, .phase = 2 * (phase_mode - 2) + 4 * (i & 1),
        .flags = (coast_first(i, join_inverse) ? COAST_FIRST : 0) |
                 (identity ? COAST_IDENTITY : 0) | (apply ? COAST_APPLIED : 0)
    };
    if (locked && delta >= INT16_MIN && delta <= INT16_MAX) {
        history->seen = true;
        history->delta = (int)delta;
    }
    /* Los inicios fuera de la ventana se vetan sin desplazarlos al borde. */
    if (nominal < 0 || (unsigned)cp > COAST_LAST || start < 0 || start > COAST_LAST ||
        delta < -cp_span || delta > cp_span || (!locked && delta)) {
        row->flags |= COAST_ERROR;
        return false;
    }
    return true;
}

/* La reserva propia persiste. Al terminar PH7 queda fija la ultima clase vista. */
static bool coast_origin(struct coast_history *history, int i, enum solo_origin origin)
{
    if (!history || (unsigned)i >= PHASE_CAPACITY ||
        (origin != SOLO_OWN && origin != SOLO_ARENA)) return false;
    const bool ok = (!history->owned || origin == SOLO_OWN) &&
                    (i < ANCHOR_CAL || history->previous == SOLO_UNKNOWN ||
                     history->previous == origin);
    if (origin == SOLO_OWN) history->owned = true;
    if (ok) history->previous = origin;
    return ok;
}

/* Cotejar las mitades con los RE disponibles en SF5 y las reservas de cada epoca. */
static bool coast_quality(int i)
{
    const struct quality_saved *q = &quality_rows[i];
    const struct smooth_row *m = &anchor_run->smooth[i];
    const struct late_row *l = twin_read_late(i);
    const struct epoch_counts *e = &anchor_run->epoch[i];
    const bool measured = i >= ANCHOR_CAL;
    if (!l || m->b != measured || m->err || m->applied != measured || q->invalid ||
        q->nr < 1 || q->nr > 50 || q->rb < 0 || q->rb > 50 - q->nr ||
        q->cfi < 1 || q->cfi > 3 || q->k < 40 || q->k > TWIN_MAX_K ||
        q->k % (q->k > 512 ? 16 : 8)) return false;
    const int lo = q->rb, hi = lo + q->nr;
    const int segments = 1 + (lo < 25 && hi > 25);
    const int left = lo < 22 ? 22 : lo, right = hi > 28 ? 28 : hi;
    const int center = right > left ? right - left : 0;
    static const int first[] = {16, 12, 6};
    const int n0 = 4 * ((first[q->cfi - 1] + 16) * q->nr - 12 * center);
    const int n1 = 144 * q->nr, n = 3 * (q->k + 4);
    if (n0 != q->n0 || n1 != q->n1 || n0 != m->n0 || n1 != m->n1 ||
        n + 16 > TWIN_NCB || 3 * 32 * ((q->k + 4 + 31) / 32) > TWIN_NCB ||
        ((n0 + n1 + n - 1) / n) * 127 >= 10000 ||
        m->interior != 8 * (q->nr - segments) || m->zero > n0 + n1 ||
        (unsigned)q->f01 > 10000 || (unsigned)q->f23 > 10000 ||
        (unsigned)q->t01 > 10000 || q->angle < -3142 || q->angle > 3142 ||
        (unsigned)q->d0 > 10000 || (unsigned)q->d1 > 10000 ||
        m->d0 > 10000 || m->d1 > 10000 || m->t01 > 10000) return false;
    if (!measured) return !e->updates11 && !e->held11 && !e->tail16;
    return l->flags == (epoch_assignment(i) | 2U | 16U) &&
           l->n4 == 4 * q->nr - 2 * segments && l->n23 == 2 * (q->nr - segments) &&
           l->n23 && l->n8 == 2 * l->n23 && l->edge == 2 * segments &&
           l->t23a <= 10000 && l->t23b <= 10000 && l->t11a <= 10000 &&
           l->t11b <= 10000 && l->d11a <= 10000 && l->d11b <= 10000 &&
           !e->updates11 && e->held11 == 4 * q->nr && e->tail16 == 4 * q->nr;
}

/* Una ausencia real no aporta geometria, iteraciones, reservas ni recortes. */
static bool coast_absent(int i, const struct twin_primary *p)
{
    const bool measured = i >= ANCHOR_CAL;
    const struct smooth_row smooth = {.b = measured};
    const struct late_row late = {.flags = epoch_assignment(i)};
    const struct quality_saved q = {0};
    const struct epoch_counts epoch = {0};
    return p->len == 0 && p->iteration == UINT32_MAX && p->origin == SOLO_UNKNOWN &&
           !p->k && !p->prefix && !p->paired && !p->equal &&
           !si_used_cfi && si_used_rv == -1 && !phase_rows[i].crc && !phase_rows[i].uper &&
           !join_rows[i].trust && !join_rows[i].accepted && !join_rows[i].used &&
           !memcmp(&quality_rows[i], &q, sizeof q) &&
           !memcmp(&anchor_run->smooth[i], &smooth, sizeof smooth) &&
           !memcmp(twin_read_late(i), &late, sizeof late) &&
           !memcmp(&anchor_run->epoch[i], &epoch, sizeof epoch);
}

/* Comprobar las dos votaciones y la mascara antes de clasificar el resultado.
 * El control SF6 nunca prueba una asignacion. SF5 puede ser no nulo sin SI. */
static bool coast_source(int i, bool valid_slot, const struct twin_primary *p)
{
    const struct phase_row *ph = &phase_rows[i];
    const struct join_result *j = &join_rows[i];
    const bool measured = i >= ANCHOR_CAL;
    const struct gain_row *r = measured ? &anchor_run->gains[i - ANCHOR_CAL] : NULL;
    const int phase = 2 * (phase_mode - 2) + 4 * (i & 1);
    if (!valid_slot || !p || p->rc || p->len < 0 || (size_t)p->len > sizeof p->payload ||
        p->six || p->five > 7 || ph->veto || !ph->ok || !ph->work || ph->phase != phase ||
        ph->arm != phase_mode - 2 || ph->rv != (ph->grant ? join_rv(phase) : -1) ||
        ph->step != (!i ? 0 : measured ? 6 : 2) || (i ? ph->dt <= 0 : ph->dt != 0) ||
        ph->grant != j->trust || ph->crc != ph->uper || ph->crc != j->accepted ||
        j->mix != !measured || (j->used && (measured || !(i & 1) || !ph->grant)) ||
        (measured && (join_state.current || join_state.k)) || twin_active ||
        quality_current || smooth_current || late_current || epoch_current ||
        !gain_valid(i, r)) return false;
    if (!ph->grant) return coast_absent(i, p);
    const int g = si_used_cfi, normalized = verdict(&p->vote), raw = verdict(&p->raw);
    return g >= 1 && g <= 3 && p->five == (1U << (g - 1)) &&
           (!normalized || normalized == g) && (!raw || raw == g) &&
           si_used_rv == ph->rv && twin_source(i, true, p) && coast_quality(i) &&
           (!measured || p->equal);
}

/* Calibrar con la suma original. No alimentar el antecedente de prefijo. */
static void coast_calibration(int i, bool valid_slot, const struct twin_primary *p,
                              struct coast_history *history)
{
    if ((unsigned)i >= ANCHOR_CAL) return;
    bool ok = coast_source(i, valid_slot, p);
    if (phase_rows[i].grant && !coast_origin(history, i, p->origin)) ok = false;
    twin_data()->calibration[i] = !ok ? TWIN_FAULT : !phase_rows[i].grant ? 0 :
                                  p->iteration ? p->iteration : TWIN_END;
    if (!ok) anchor_run->transport_error = 1;
}

/* Las dos rutas prestan las mismas filas al PHY. Siempre devolver las de A. */
struct coast_fields {
    struct phase_row phase;
    struct join_result join;
    struct quality_saved quality;
    struct smooth_row smooth;
    struct gain_row gain;
    struct late_row late;
    struct epoch_counts epoch;
};

static void coast_save(int i, struct coast_fields *f)
{
    f->phase = phase_rows[i];
    f->join = join_rows[i];
    f->quality = quality_rows[i];
    f->smooth = anchor_run->smooth[i];
    f->gain = anchor_run->gains[i - ANCHOR_CAL];
    f->late = *twin_late(i);
    f->epoch = anchor_run->epoch[i];
}

static void coast_restore(int i, const struct coast_fields *f)
{
    phase_rows[i] = f->phase;
    join_rows[i] = f->join;
    quality_rows[i] = f->quality;
    anchor_run->smooth[i] = f->smooth;
    anchor_run->gains[i - ANCHOR_CAL] = f->gain;
    *twin_late(i) = f->late;
    anchor_run->epoch[i] = f->epoch;
}

/* Guardar solo los contadores que sched_save no cubre. Nunca reiniciar el pool. */
struct coast_ledger {
    struct span_bank_stats bank;
    struct reuse_row reuse[2];
    unsigned submit, join, busy, stack, retries;
};

static void coast_account(struct coast_ledger *l)
{
    l->bank = span_stats;
    memcpy(l->reuse, reuse_rows, sizeof l->reuse);
    l->submit = dual_submit;
    l->join = dual_join;
    l->busy = dual_busy;
    l->stack = dual_stack;
    l->retries = fallback;
}

static void coast_return(const struct coast_ledger *l)
{
    span_stats = l->bank;
    memcpy(reuse_rows, l->reuse, sizeof l->reuse);
    dual_submit = l->submit;
    dual_join = l->join;
    dual_busy = l->busy;
    dual_stack = l->stack;
    fallback = l->retries;
}

/* En B el origen de las diferencias es cero. En A se conservan los totales. */
static bool coast_done(const struct coast_ledger *before)
{
    const struct span_bank_stats *b = &before->bank;
    if (span_stats.n != b->n + 1 || span_stats.ok != b->ok + 1 ||
        span_stats.clear != b->clear + 1 || span_stats.put != b->put + 3 ||
        span_stats.get != b->get + 3 || span_stats.err != b->err ||
        span_stats.bad != b->bad || span_stats.cmp != b->cmp || span_stats.orig != b->orig ||
        span_stats.save <= b->save || span_stats.load <= b->load || span_stats.wipe <= b->wipe ||
        dual_submit != before->submit + 2 || dual_join != before->join + 2 ||
        dual_submit != dual_join || dual_busy != before->busy || !dual_stack ||
        fallback != before->retries || dual_on != 1 || scratch_stats.err || pusch_arena_mark())
        return false;
    for (int k = 0; k < 2; k++) {
        const struct reuse_row *r = &reuse_rows[k], *s = &before->reuse[k];
        const unsigned u2 = r->used2 - s->used2, u3 = r->used3 - s->used3;
        if (r->calls != s->calls + 1 || r->active != s->active + 1 ||
            !u2 || u2 > 144 || !u3 || u3 > 144 ||
            r->want2 - s->want2 != u2 || r->want3 - s->want3 != u3 ||
            r->fail != s->fail || r->diff != s->diff || r->bad != s->bad ||
            r->bins != s->bins || r->llr != s->llr) return false;
    }
    return true;
}

/* B se limita a la misma SI publica. Ningun evento alcanza L0, L1, FULL ni HYP. */
static void coast_shadow(int i, const uint32_t *words, int start, float cfo,
                         struct twin_primary *p)
{
    struct phase_row *ph = &phase_rows[i];
    struct join_result *j = &join_rows[i];
    window_slot = 0;
    esp_sdr_dl_set_cfo(cfo);
    p->rc = esp_sdr_cfi4(words, burst_n, start, &p->vote);
    if (!p->rc) p->raw = unscaled;
    esp_sdr_dl_set_cfo(cfo);
    twin_active = p->rc ? NULL : p;
    p->len = esp_sdr_si_from_capture(words, burst_n, start, 5, p->payload, sizeof p->payload);
    twin_active = NULL;
    dual_on = 1;
    span_masks(words, burst_n, start, cfo, &fallback, &p->five, &p->six);
    ph->veto = p->six != 0;
    ph->grant = si_used_cfi >= 1 && si_used_cfi <= 3;
    ph->crc = p->len > 0;
    ph->uper = 0;
    j->trust = ph->grant && !p->rc && p->len >= 0 && !p->six &&
               p->five == (1U << (si_used_cfi - 1));
    if (ph->crc && (size_t)p->len <= sizeof p->payload) {
        struct sib1_info info = {0};
        p->prefix = sib1_cell(p->payload, p->len, &info) == 0;
        ph->uper = probe_parse(p->payload, p->len) == 0;
        discard(&info, sizeof info);
    }
}

/* Ejecutar una sola primaria. El resultado y los bytes duran hasta el cotejo local. */
struct coast_trial {
    struct twin_primary p;
    struct coast_fields f;
    unsigned code;
};
_Static_assert(sizeof(struct coast_trial) <= 400 && sizeof(struct coast_ledger) <= 192,
               "COAST limite de trabajo local");

static __attribute__((noinline)) void coast_run(struct stats *s, const uint32_t *words, int i,
        int start, float cfo, bool valid_slot, bool shadow, struct coast_history *history,
        struct coast_trial *trial)
{
    static const struct coast_ledger zero = {0};
    struct coast_ledger before;
    struct coast_fields saved;
    struct phase_row *ph = &phase_rows[i];
    struct join_result *j = &join_rows[i];
    struct twin_primary *p = &trial->p;
    const int slot = window_slot, cfi = si_used_cfi, rv = si_used_rv, on = dual_on;
    const float old_cfo = esp_sdr_dl_get_cfo();
    struct cfi_pair raw = unscaled;
    coast_account(&before);
    if (shadow) {
        coast_save(i, &saved);
        sched_save();
        coast_return(&zero);
        *j = (struct join_result){0};
        ph->work = ph->grant = ph->crc = ph->uper = ph->veto = 0;
        ph->rv = -1;
        quality_rows[i] = (struct quality_saved){0};
        anchor_run->smooth[i] = (struct smooth_row){.b = 1};
        anchor_run->gains[i - ANCHOR_CAL] = (struct gain_row){.flags = GAIN_PLAN};
        *twin_late(i) = (struct late_row){.flags = epoch_assignment(i)};
        anchor_run->epoch[i] = (struct epoch_counts){0};
    }
    angle_begin();
    smooth_current = &anchor_run->smooth[i];
    late_current = twin_late(i);
    epoch_current = &anchor_run->epoch[i];
    p->iteration = UINT32_MAX;
    if (shadow) {
        coast_shadow(i, words, start, cfo, p);
    } else {
        const int grants = s->grants, crc = s->si_crc, parsed = status_counts[0];
        inspect_capture(s, words, start, cfo, p, true);
        ph->grant = s->grants > grants;
        ph->crc = s->si_crc > crc;
        ph->uper = status_counts[0] > parsed;
    }
    bool ok = quality_current == &anchor_run->work && smooth_current == &anchor_run->smooth[i] &&
              late_current == twin_late(i) && epoch_current == &anchor_run->epoch[i] &&
              !window_slot && !twin_active && !join_state.k && !join_state.current;
    if (!ph->grant) {
        const struct quality_row empty = {0};
        if (memcmp(&anchor_run->work, &empty, sizeof empty)) ok = false;
    }
    epoch_current = NULL;
    late_current = NULL;
    smooth_current = NULL;
    quality_current = NULL;
    ph->work = 1;
    ph->rv = si_used_rv;
    angle_finish(i, ph->grant);
    j->accepted = valid_slot && ph->rv == join_rv(ph->phase) && j->trust && ph->crc && ph->uper;
    /* Antes de restaurar B comprobar los bancos y conservar todo veto tecnico. */
    if (!coast_done(shadow ? &zero : &before) || !coast_source(i, valid_slot, p)) ok = false;
    if (ph->grant && !coast_origin(history, i, p->origin)) ok = false;
    trial->code = !ok ? TWIN_FAULT : !ph->grant ? 0 : p->iteration ? p->iteration : TWIN_END;
    coast_save(i, &trial->f);
    discard(join_soft, sizeof twin_data()->circular);
    if (shadow) {
        sched_restore();
        coast_return(&before);
        coast_restore(i, &saved);
        esp_sdr_dl_set_cfo(old_cfo);
        window_slot = slot;
        unscaled = raw;
        si_used_cfi = cfi;
        si_used_rv = rv;
        dual_on = on;
        discard(&saved, sizeof saved);
    }
    discard(&before, sizeof before);
    discard(&raw, sizeof raw);
}

/* Comparar solo campos definidos. Las filas numericas no tienen relleno. */
static bool coast_identical(const struct coast_trial *a, const struct coast_trial *b)
{
    const struct twin_primary *x = &a->p, *y = &b->p;
    const struct coast_fields *u = &a->f, *v = &b->f;
    return a->code == b->code && x->rc == y->rc && x->len == y->len &&
           x->k == y->k && x->rv == y->rv && x->iteration == y->iteration &&
           x->origin == y->origin && x->prefix == y->prefix && x->paired == y->paired &&
           x->equal == y->equal && x->five == y->five && x->six == y->six &&
           probe_same(&x->vote, &y->vote) && probe_same(&x->raw, &y->raw) &&
           u->phase.grant == v->phase.grant && u->phase.rv == v->phase.rv &&
           u->phase.crc == v->phase.crc && u->phase.uper == v->phase.uper &&
           u->phase.veto == v->phase.veto && u->phase.phase == v->phase.phase &&
           !memcmp(&u->join, &v->join, sizeof u->join) &&
           !memcmp(&u->quality, &v->quality, sizeof u->quality) &&
           !memcmp(&u->smooth, &v->smooth, sizeof u->smooth) &&
           !memcmp(&u->gain, &v->gain, sizeof u->gain) &&
           !memcmp(&u->late, &v->late, sizeof u->late) &&
           !memcmp(&u->epoch, &v->epoch, sizeof u->epoch);
}

/* El CRC pertenece al bloque comparado. Una longitud distinta nunca coincide. */
static void coast_compare(struct coast_row *out, bool identical,
                          const struct coast_trial *a, const struct coast_trial *b)
{
    if (a->code == TWIN_FAULT || b->code == TWIN_FAULT ||
        (identical && !coast_identical(a, b)) ||
        (a->f.phase.grant && b->f.phase.grant && a->p.origin != b->p.origin))
        out->flags |= COAST_ERROR;
    if ((identical && a->f.phase.grant && b->f.phase.grant) ||
        (a->f.join.accepted && b->f.join.accepted)) {
        if (a->p.k != b->p.k || a->p.k <= 24 || a->p.k > JOIN_BITS || a->p.k % 8) {
            out->flags |= COAST_ERROR;
        } else {
            out->flags |= COAST_COMPARE;
            if (!memcmp(a->p.payload, b->p.payload, a->p.k / 8)) out->flags |= COAST_SAME;
            else out->flags |= COAST_ERROR;
        }
    }
}

/* Publicar solo las magnitudes de los pilotos y simbolos empleados por W. */
static void coast_compact(int i, struct coast_row *out, const struct coast_trial *a,
                          const struct coast_trial *b)
{
    const int t = i - ANCHOR_CAL;
    const struct coast_fields *f = &b->f;
    out->mask_a = (a->p.five & 15U) | ((a->p.six & 15U) << 4);
    out->mask_b = (b->p.five & 15U) | ((b->p.six & 15U) << 4);
    if (a->f.phase.grant) out->clip_a = a->f.gain.clip_w;
    if (f->phase.grant && ((unsigned)f->quality.rb > UINT8_MAX ||
        (unsigned)f->quality.nr > UINT8_MAX || (unsigned)f->quality.cfi > UINT8_MAX ||
        f->quality.k < 0 || f->phase.rv < 0 || f->phase.phase < 0)) {
        /* Un error no autoriza truncar una magnitud al publicarla. */
        out->flags |= COAST_ERROR;
    } else if (f->phase.grant) {
        out->k = (uint16_t)f->quality.k;
        out->rb = (uint8_t)f->quality.rb;
        out->nr = (uint8_t)f->quality.nr;
        out->cfi = (uint8_t)f->quality.cfi;
        out->rv = (uint8_t)f->phase.rv;
        out->phase = (uint8_t)f->phase.phase;
        out->t01 = f->smooth.t01;
        out->t23 = f->late.t23b;
        out->t11 = f->late.t11b;
        out->d0 = f->smooth.d0;
        out->d1 = f->smooth.d1;
        out->d11 = f->late.d11b;
        out->clip_b = f->gain.clip_w;
        if (b->p.prefix) out->flags |= COAST_PREFIX;
        if (f->phase.uper) out->flags |= COAST_UPER;
    }
    if (a->p.origin == SOLO_ARENA || b->p.origin == SOLO_ARENA)
        twin_data()->arena[t / 8] |= 1U << (t % 8);
    twin_data()->state[t] = a->code | (b->code << 4);
    anchor_run->coast[t] = *out;
    if (out->flags & COAST_ERROR) anchor_run->transport_error = 1;
}

/* Un solo reloj, una sola captura y dos primarias. El orden no cambia Y1. */
static __attribute__((noinline)) void coast_pair(struct stats *s, const uint32_t *words, int i,
        int nominal, int cp, float cfo, bool valid_slot, struct coast_history *history)
{
    if (!anchor_run || !phase_rows || !history || !g_x0 ||
        i < ANCHOR_CAL || i >= PHASE_CAPACITY) {
        if (anchor_run) anchor_run->transport_error = 1;
        return;
    }
    const struct phase_row *ph = &phase_rows[i];
    struct coast_row out = {.rv = UINT8_MAX};
    struct coast_trial arms_local[2] = {0};
    const bool starts = coast_start(i, nominal, cp, ph->lock, history, &out);
    const bool ready = s && words && phase_count == i + 1 && plan == 2 && BATCH_ONLY &&
                       join_soft == twin_data()->circular && late_rows == twin_data()->late &&
                       quality_rows == anchor_run->rows && !join_state.current && !join_state.k &&
                       !join_rows[i].mix && !join_rows[i].used && !twin_active &&
                       !quality_current && !smooth_current && !late_current && !epoch_current &&
                       dual_submit == dual_join && ph->lock <= 1 && ph->offset >= 0 &&
                       ph->offset <= 40 * us && nominal == (8 * ph->offset + 62) / 125 &&
                       (int64_t)nominal + ph->cp == cp && (!ph->cp || ph->lock);
    const bool first = (out.flags & COAST_FIRST) != 0;
    for (int pass = 0; pass < 2; pass++) {
        const bool shadow = first ^ pass;
        struct coast_trial *trial = &arms_local[shadow];
        const int start = shadow ? out.start : cp;
        if (!ready || (unsigned)start > COAST_LAST || (shadow && !starts) ||
            dual_submit != dual_join || twin_active || join_state.current || join_state.k) {
            trial->code = TWIN_FAULT;
            continue;
        }
        coast_run(s, words, i, start, cfo, valid_slot, shadow, history, trial);
    }
    coast_compare(&out, cp == out.start, &arms_local[0], &arms_local[1]);
    coast_compact(i, &out, &arms_local[0], &arms_local[1]);
    discard(arms_local, sizeof arms_local);
    discard(&out, sizeof out);
}
