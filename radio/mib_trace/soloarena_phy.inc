/* SPDX-License-Identifier: AGPL-3.0-or-later */
#if !CONFIG_LTE_PHY_ANY_CELL
#error SOLOARENA requiere la imagen de recepcion publica
#endif

/* Solo SI puede crear el bloque propio. Nunca asignar aqui uno temporal. */
static srsran_tdec_t *si_decoder;

/* Comparar intervalos sin sumar longitudes a las direcciones. */
static bool solo_overlap(const void *p, size_t n, const void *q, size_t m)
{
    const uintptr_t a = (uintptr_t)p, b = (uintptr_t)q;
    return a <= b ? b - a < n : a - b < m;
}

/* Ningun puntero temporal sale de esta llamada. El propietario de la arena
 * borra las reservas parciales y completas tras volver, tambien en error. */
static int solo_trial(const int16_t *llr, int k, uint8_t *out, enum solo_origin primary,
                      enum solo_origin *shadow, const struct pusch_workspace *idle)
{
    const size_t n = 3U * (k + 4);
    const size_t bytes = (n + 16U) * sizeof *llr;
    int16_t *input = pusch_arena_alloc(bytes);
    if (!input || (uintptr_t)input % 16 || (void *)input != idle->data ||
        bytes > idle->capacity || pusch_arena_mark() != bytes) return -SOLO_INPUT;
    memcpy(input, llr, n * sizeof *input);
    memset(input + n, 0, 16U * sizeof *input);

    /* Como en SI, el bloque propio tiene prioridad. La alternativa debe
     * quedar despues de la cola de ceros y dentro de la arena vigente. */
    srsran_tdec_t *tdec = si_decoder;
    if (!tdec) {
        tdec = pusch_arena_alloc(sizeof *tdec);
        const size_t end = pusch_arena_mark();
        if (!tdec || end > idle->capacity || end < bytes + sizeof *tdec ||
            (void *)tdec != idle->data + (end - sizeof *tdec)) return -SOLO_DECODER;
    } else if (solo_overlap(tdec, sizeof *tdec, idle->data, idle->capacity)) {
        return -SOLO_DECODER;
    }
    if ((uintptr_t)tdec % 16) return -SOLO_DECODER;
    *shadow = si_decoder ? SOLO_OWN : SOLO_ARENA;
    if (primary != *shadow) return -SOLO_ORIGIN;

    struct gap_block block = {.turbo = true};
    int crc = 0;
    sched_save();
    memset(&gap_session, 0, sizeof gap_session);
    memset(&cost_session, 0, sizeof cost_session);
    public_grants = 0;
    int result = pdsch_turbo(&block, tdec, input, k, out, &crc);
    if (result || block.stopped || block.accepted > 8 || crc != (block.accepted != 0) ||
        cost_session.calls != (block.accepted ? block.accepted : 8U) ||
        cost_session.unsupported || gap_session.uniform > cost_session.calls ||
        public_grants) result = -SOLO_TURBO;
    else result = (int)block.accepted;
    sched_restore();
    /* El bloque temporal se borra con la arena, nunca tras devolverla. */
    if (*shadow == SOLO_OWN) batch_erase(tdec, sizeof *tdec);
    batch_erase(&block, sizeof block);
    return result;
}

/* Devolver de cero a ocho o el negativo de la causa de rechazo. Una arena
 * sin inicializar no se entrega al asignador, que intentaria crearla. */
int solo_decode(int16_t *llr, int k, uint8_t *out, size_t capacity,
                enum solo_origin primary, enum solo_origin *shadow)
{
    _Static_assert(COST_ACTIVE == 0, "SOLOARENA requiere el turbo sin recortes");
    if (!shadow) return -SOLO_ARGS;
    *shadow = SOLO_UNKNOWN;
    if (!llr || !out || k <= 24 || k > 8 * SOLO_MAX_BYTES || k % 8 ||
        (size_t)(k / 8) > capacity) return -SOLO_ARGS;
    if (dual_submit != dual_join || quality_current || smooth_current ||
        late_current || epoch_current) return -SOLO_ACTIVE;
    if (pusch_arena_mark()) return -SOLO_BUSY;
    const struct pusch_workspace idle = pusch_arena_exchange((struct pusch_workspace){0});
    (void)pusch_arena_exchange(idle);
    if (idle.used) return -SOLO_BUSY;
    if (!idle.data || !idle.capacity) return -SOLO_INPUT;
    const size_t source_bytes = 3U * (k + 4) * sizeof *llr;
    if ((si_decoder && (solo_overlap(llr, source_bytes, si_decoder, sizeof *si_decoder) ||
                         solo_overlap(out, k / 8, si_decoder, sizeof *si_decoder))) ||
        solo_overlap(llr, source_bytes, out, k / 8) ||
        solo_overlap(llr, source_bytes, idle.data, idle.capacity) ||
        solo_overlap(out, k / 8, idle.data, idle.capacity)) return -SOLO_ARGS;

    int result = solo_trial(llr, k, out, primary, shadow, &idle);
    /* Limitar el borrado al espacio de esta llamada. El marcador inicial
     * era cero y no habia trabajadores ni referencias pendientes. */
    const size_t used = pusch_arena_mark();
    batch_erase(idle.data, used <= idle.capacity ? used : idle.capacity);
    struct pusch_workspace done = pusch_arena_exchange(idle);
    if (done.data != idle.data || done.capacity != idle.capacity || done.used != used ||
        used > idle.capacity || (!used && result != -SOLO_INPUT) || pusch_arena_mark())
        result = -SOLO_RESTORE;
    if (result < 0) batch_erase(out, k / 8);
    return result;
}
