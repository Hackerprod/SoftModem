/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Prestamo local hasta cerrar ambas mascaras. Solo el propietario de la
 * inspeccion puede conservar momentaneamente los bytes de esta lectura. */
struct twin_primary {
    uint8_t payload[JOIN_BYTES];
    int k, rv, len;
    unsigned iteration;
    enum solo_origin origin;
    bool prefix, equal, paired;
};
static struct twin_primary *twin_active;

/* Negar el segundo circular si aun hay una suma o una reserva previa. */
int16_t *twin_buffer(bool *identity)
{
    const int i = phase_count - 1;
    if (!identity || !twin_active || twin_active->paired || !phase_rows ||
        !gain_current() || !join_soft || !g_x0 || join_soft != twin_data()->circular ||
        !twin_late(i) || late_current != twin_late(i) || epoch_current != &anchor_run->epoch[i] ||
        join_state.current || join_state.k || join_rows[i].mix || join_rows[i].used)
        return NULL;
    *identity = twin_control(i);
    return join_soft;
}

/* Congelar el resultado de memcmp antes de prestar la primaria al turbo. */
bool twin_inputs(int k, int rv, bool equal)
{
    bool identity;
    if (!twin_buffer(&identity) || (identity && !equal) ||
        k <= 24 || k > JOIN_BITS || k % 8 || (unsigned)rv > 3) return false;
    twin_active->k = k;
    twin_active->rv = rv;
    twin_active->paired = true;
    twin_active->equal = equal;
    return true;
}

/* La calibracion conserva exactamente la suma saturada de JOIN.
 * La fase de diagnostico solo registra la procedencia y la iteracion. */
unsigned *sib_pair_llr(int16_t *demi, int k, int rv, enum solo_origin origin)
{
    struct twin_primary *p = twin_active;
    if (!p || !demi || !join_soft || !phase_rows || phase_count <= 0 ||
        phase_count > PHASE_CAPACITY || k <= 24 || k > JOIN_BITS || k % 8 ||
        rv != join_rv(phase_rows[phase_count - 1].phase) ||
        (origin != SOLO_ARENA && origin != SOLO_OWN) || p->origin != SOLO_UNKNOWN)
        return NULL;
    struct join_result *j = join_state.current;
    if (phase_count <= ANCHOR_CAL) {
        if (p->paired || (j && (j != &join_rows[phase_count - 1] || !j->mix))) return NULL;
        p->k = k;
        p->rv = rv;
        const int n = 3 * (k + 4);
        if (j && !join_state.second) {
            memcpy(join_soft, demi, n * sizeof *demi);
            join_state.k = k;
        } else if (j && join_state.k == k) {
            for (int t = 0; t < n; t++) {
                int32_t sum = (int32_t)demi[t] + join_soft[t];
                demi[t] = sum > INT16_MAX ? INT16_MAX : sum < INT16_MIN ? INT16_MIN : (int16_t)sum;
            }
            j->used = 1;
        }
    } else if (!p->paired || p->k != k || p->rv != rv || j || join_state.k) {
        return NULL;
    }
    p->origin = origin;
    return &p->iteration;
}

static int probe_parse(const uint8_t *data, int len);

/* Comprobar la lectura real y su mascara independiente antes de la segunda
 * llamada. Una iteracion nula solo representa agotamiento con cierre normal. */
static bool twin_source(int i, bool valid, const struct twin_primary *p)
{
    const struct phase_row *ph = &phase_rows[i];
    const struct quality_saved *q = &quality_rows[i];
    const struct join_result *j = &join_rows[i];
    const int phase = 2 * (phase_mode - 2) + 4 * (i & 1);
    if (!valid || !p || !ph->ok || !ph->work || !ph->grant || ph->veto ||
        !j->trust || j->mix != (i < ANCHOR_CAL) || (i >= ANCHOR_CAL && j->used) ||
        ph->arm != phase_mode - 2 || ph->phase != phase || ph->rv != join_rv(phase) ||
        p->rv != ph->rv || p->k <= 24 || p->k > JOIN_BITS || p->k % 8 ||
        q->k != p->k || q->invalid || q->nr < 1 || q->nr > 50 ||
        q->rb < 0 || q->rb > 50 - q->nr || q->cfi < 1 || q->cfi > 3 ||
        si_used_cfi != q->cfi || anchor_run->smooth[i].err ||
        (p->origin != SOLO_OWN && p->origin != SOLO_ARENA) || p->iteration > 8 ||
        p->paired != (i >= ANCHOR_CAL) || ph->crc != (p->iteration != 0) ||
        p->len != (ph->crc ? p->k / 8 - (int)ESP_SDR_RAR_CRC_BYTES : 0) ||
        p->prefix != ph->crc || ph->uper != ph->crc || j->accepted != ph->crc)
        return false;
    if (i < ANCHOR_CAL) return !p->equal;
    const struct gain_row *r = &anchor_run->gains[i - ANCHOR_CAL];
    const unsigned plan = gain_plan(i, join_inverse);
    const unsigned active = plan | GAIN_PRESENT | (plan ? GAIN_APPLIED : 0);
    return (r->flags & (GAIN_PLAN | GAIN_PRESENT | GAIN_APPLIED | GAIN_ERROR)) == active &&
           !(r->flags & ~GAIN_MASK) && twin_late(i) && !(twin_late(i)->flags & (1U << 3)) &&
           (!twin_control(i) || p->equal) && !join_state.current && !join_state.k;
}

/* Una respuesta negativa de solo_decode es tecnica y nunca agotamiento.
 * Los bytes de ambos CRC se incluyen siempre que se comparan las salidas. */
static bool twin_compare(int i, const struct twin_primary *p, struct gain_row *r, uint8_t *state)
{
    uint8_t out[JOIN_BYTES] = {0};
    enum solo_origin shadow = SOLO_UNKNOWN;
    const int call = solo_decode(join_soft, p->k, out, sizeof out, p->origin, &shadow);
    const bool complete = call >= 0 && call <= 8 && shadow == p->origin;
    bool ok = complete;
    if (complete) {
        const bool crc = call != 0;
        const bool control = twin_control(i);
        bool prefix = false, uper = false;
        *state |= (uint8_t)((crc ? call : TWIN_END) << 4);
        if (crc) {
            struct sib1_info info = {0};
            const int len = p->k / 8 - (int)ESP_SDR_RAR_CRC_BYTES;
            prefix = sib1_cell(out, len, &info) == 0;
            uper = probe_parse(out, len) == 0;
            discard(&info, sizeof info);
        }
        if (prefix) r->flags |= TWIN_PREFIX2;
        if (uper) r->flags |= TWIN_UPER2;
        if (shadow == SOLO_ARENA) r->flags |= TWIN_ARENA;
        if (control) r->flags |= TWIN_IDENTITY;
        if (prefix != crc || uper != crc) ok = false;
        if (p->equal || control || (p->iteration && crc)) {
            r->flags |= TWIN_COMPARE;
            if (!memcmp(p->payload, out, p->k / 8)) r->flags |= TWIN_SAME;
            else ok = false;
        }
        if ((p->equal || control) && (!p->equal || p->iteration != (unsigned)call ||
            p->prefix != prefix || phase_rows[i].uper != uper)) ok = false;
    } else {
        *state |= (uint8_t)(TWIN_FAULT << 4);
    }
    discard(out, sizeof out);
    return ok;
}

/* Conservar la primaria si falla el observador. En calibracion JOIN todavia
 * es propietario de la memoria hasta que su segundo miembro se resuelva. */
static void twin_finish(int i, bool valid, struct twin_primary *primary)
{
    if (i < 0 || i >= PHASE_CAPACITY || !g_x0 || !anchor_run || !phase_rows ||
        !quality_rows || !join_soft) return;
    const bool measured = i >= ANCHOR_CAL;
    struct twin_storage *data = twin_data();
    struct gain_row *r = measured ? &anchor_run->gains[i - ANCHOR_CAL] : NULL;
    uint8_t *state = measured ? &data->state[i - ANCHOR_CAL] : &data->calibration[i];
    if (phase_rows[i].grant) {
        *state = primary && primary->origin != SOLO_UNKNOWN && primary->iteration <= 8 ?
                 (primary->iteration ? primary->iteration : TWIN_END) : TWIN_FAULT;
        bool ok = !twin_active && twin_source(i, valid, primary);
        if (measured) {
            const int t = i - ANCHOR_CAL;
            if (primary && primary->prefix) r->flags |= TWIN_PREFIX;
            if (primary && primary->paired && primary->equal)
                data->equal[t / 8] |= 1U << (t % 8);
            if (ok) ok = twin_compare(i, primary, r, state);
            if (!ok) r->flags |= GAIN_ERROR;
        } else if (!ok) {
            *state = TWIN_FAULT;
        }
    }
    if (measured) discard(join_soft, sizeof data->circular);
}
