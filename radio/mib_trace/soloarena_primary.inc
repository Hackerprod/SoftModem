/* SPDX-License-Identifier: AGPL-3.0-or-later */
    /* Registrar la procedencia en el punto de reserva. Solo se presta la
     * iteracion para devolver el resultado antes del cierre de la mascara. */
    srsran_tdec_t *tdec = control ? control->decoder : NULL;
    enum solo_origin origin = SOLO_OWN;
    if (!tdec) {
        tdec = pusch_arena_alloc(sizeof *tdec);
        origin = tdec ? SOLO_ARENA : SOLO_UNKNOWN;
    }
    if (borrowed) saved = pusch_arena_exchange(control->turbo_workspace);
    if (gap) gap->turbo = true;
    unsigned *solo_iteration = NULL;
    if (gap && subframe == 5 && tdec)
        solo_iteration = sib_pair_llr(demi, K, rv, origin);
