/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Public SI only. Insert immediately after public_mask in the RX monitor. */
static void batch_erase(void *data, size_t bytes)
{
    volatile unsigned char *p = data;
    while (bytes--) *p++ = 0;
}

/* The original path also starts its allocations at the arena base. */
static void batch_release(void)
{
    size_t used = pusch_arena_mark();
    pusch_arena_reset();
    if (used) {
        void *base = pusch_arena_alloc(used);
        if (base) memset(base, 0, used);
        pusch_arena_reset();
    }
    if (FOUR_PORTS) {
        memset(g_h2, 0, sizeof(g_h2));
        memset(g_h3, 0, sizeof(g_h3));
    }
}

/* Restart scrambling and grant validation independently for every CFI. */
static int batch_decode(float *soft, int nregs, int sf)
{
    srsran_sequence_state_t seq;
    float scr[72];
    struct esp_sdr_rar_dl_grant grant = {0};
    srsran_sequence_state_init(&seq, sf * 512U + PCI);
    for (int cce = 0; cce < nregs / 9; cce++) {
        srsran_sequence_state_gen_f(&seq, 1.0f, scr, 72);
        for (int i = 0; i < 72; i++) soft[cce * 72 + i] *= scr[i];
    }
    int ret = pdcch_decode_common(soft, nregs, 0xffff, &grant);
    batch_erase(&grant, sizeof(grant));
    batch_erase(scr, sizeof(scr));
    batch_erase(&seq, sizeof(seq));
    return ret;
}

unsigned batch_mask(const uint32_t *words, int n, int start, float cfo, int sf, unsigned *fallback);
unsigned batch_mask(const uint32_t *words, int n, int start, float cfo, int sf, unsigned *fallback)
{
    const float saved_cfo = esp_sdr_dl_get_cfo();
    unsigned mask = 0;
    int counts[3];
    float *soft[3];
    pusch_arena_reset();
    if (!words || n <= 0 || start < 0 || (sf != 5 && sf != 6) ||
        PCI != CELL_TAB_PCI || !common_dl_rnti(0xffff)) goto original;
#if CONFIG_LTE_PHY_ANY_CELL
    if (g_ports != 1 && g_ports != 2 && !FOUR_PORTS) goto original;
#else
    goto original;
#endif

    /* The FFT and channel estimates are shared, never the REG order. */
    cplxf *fft = pusch_arena_alloc(sizeof(cplxf) * NFFT);
    cplxf *h0 = pusch_arena_alloc(sizeof(cplxf) * NCRS);
    cplxf *h1 = pusch_arena_alloc(sizeof(cplxf) * NCRS);
    cplxf *ref = pusch_arena_alloc(sizeof(cplxf) * NCRS);
    float *buf = pusch_arena_alloc(sizeof(float) * (2 * MAXPRB + 2 * NCRS + 8));
    if (!fft || !h0 || !h1 || !ref || !buf) goto original;
    for (int j = 0; j < 3; j++) {
        int count = cell_pdcch_nregs[j];
        if (!count || count % 9) goto original;
        counts[j] = count > 16 * 9 ? 16 * 9 : count;
        soft[j] = pusch_arena_alloc(sizeof(float) * counts[j] * 8);
        if (!soft[j]) goto original;
    }

    esp_sdr_dl_set_cfo(cfo);
    if (FOUR_PORTS) {
        demod_full_symbol(words, n, start, 1, fft, true);
        control_channel_crs_at(float_grid(fft, false), sf, 1, g_h2, g_h3, ref, buf);
    }
    demod_full_symbol(words, n, start, 0, fft, true);
    control_channel_crs(fft, sf, h0, h1, ref, buf);
    for (int symbol = 0; symbol < 3; symbol++) {
        if (symbol) demod_full_symbol(words, n, start, symbol, fft, true);
        for (int j = symbol; j < 3; j++) {
            const uint16_t *regs = cell_pdcch_regs[j];
            for (int i = 0; i < counts[j]; i++) {
                int location = regs[i] / NUSED;
                if (location > j) goto original;
                if (location == symbol)
                    pdcch_reg_llr(fft, h0, h1, regs[i] % NUSED, symbol,
                                  soft[j] + 8 * i, false, false);
            }
        }
    }
    for (int j = 0; j < 3; j++) {
        int ret = batch_decode(soft[j], counts[j], sf);
        if (ret == 1) mask |= 1U << j;
        else if (ret != 0) mask |= 1U << 3;
    }
    goto done;

original:
    /* Discard any partial work before running all three original probes. */
    batch_release();
    esp_sdr_dl_set_cfo(saved_cfo);
    if (fallback) (*fallback)++;
    mask = public_mask(words, n, start, cfo, sf);
done:
    esp_sdr_dl_set_cfo(saved_cfo);
    batch_release();
    return mask;
}
