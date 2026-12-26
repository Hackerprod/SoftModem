/* SPDX-License-Identifier: AGPL-3.0-or-later */
#if !CONFIG_LTE_PHY_ANY_CELL
#error SOLO requiere la imagen de recepcion publica
#endif

/* La reserva pertenece a SI. Ninguna sombra puede crear otro decodificador. */
static srsran_tdec_t *si_decoder;

/* Repetir el mismo turbo con su propio bloque y sin atribuirle trabajo a SI.
 * Las dos mascaras deben haber unido a sus trabajadores y devuelto la arena. */
int solo_decode(int16_t *llr, int k, uint8_t *out, size_t capacity);
int solo_decode(int16_t *llr, int k, uint8_t *out, size_t capacity)
{
    _Static_assert(COST_ACTIVE == 0, "SOLO requiere el turbo sin recortes");
    if (!llr || !out || k <= 24 || k % 8 || (size_t)(k / 8) > capacity ||
        !si_decoder || pusch_arena_mark() || dual_submit != dual_join ||
        quality_current || smooth_current || late_current || epoch_current)
        return -EINVAL;

    struct gap_block block = {.turbo = true};
    int crc = 0;
    sched_save();
    memset(&gap_session, 0, sizeof gap_session);
    memset(&cost_session, 0, sizeof cost_session);
    public_grants = 0;
    /* Reproducir la alineacion y los dieciseis ceros del final de wb.
     * JOIN puede estar lleno y la siguiente region contiene LATE. */
    const size_t n = 3 * (k + 4);
    int16_t *input = pusch_arena_alloc((n + 16) * sizeof *input);
    int result = -ENOMEM;
    if (input && !((uintptr_t)input % 16)) {
        memcpy(input, llr, n * sizeof *input);
        memset(input + n, 0, 16 * sizeof *input);
        result = pdsch_turbo(&block, si_decoder, input, k, out, &crc);
    }
    if (result || block.stopped || block.accepted > 8 || crc != (block.accepted != 0) ||
        cost_session.calls != (block.accepted ? block.accepted : 8U) ||
        cost_session.unsupported) result = -EIO;
    else result = (int)block.accepted;
    sched_restore();

    /* Todas las asignaciones del turbo pertenecen a esta arena hasta el retorno. */
    struct pusch_workspace work = pusch_arena_exchange((struct pusch_workspace){0});
    if (!work.data || !work.used || work.used > work.capacity) result = -EIO;
    else batch_erase(work.data, work.used);
    work.used = 0;
    (void)pusch_arena_exchange(work);
    batch_erase(si_decoder, sizeof *si_decoder);
    batch_erase(&block, sizeof block);
    return result;
}
