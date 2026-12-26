/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* SI ha terminado y las mascaras aun no han iniciado. Borrar tambien las
 * regiones rebobinadas de la FFT y de demi, aun en una reserva parcial.
 * Se conserva el bloque propio para que el segundo pase use la misma clase. */
static void twin_release(struct dl_control_crs *control, struct esp_sdr_rar_dl_grant *grant)
{
    struct pusch_workspace spare = pusch_arena_exchange((struct pusch_workspace){0});
    if (spare.data) batch_erase(spare.data, spare.capacity);
    spare.used = 0;
    (void)pusch_arena_exchange(spare);
    if (control->decoder) batch_erase(control->decoder, sizeof *control->decoder);
    batch_erase(control, sizeof *control);
    batch_erase(grant, sizeof *grant);
}
