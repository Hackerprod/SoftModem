/* SPDX-License-Identifier: AGPL-3.0-or-later */
extern float drift_peak(const float *, int, int, float, int *);

/* Track one PSS root on an unchanged clock grid, without claiming cell identity.
 * Leave the oscillator setting unchanged. Each timestamp uses the actual ADC start.
 * Never feed an observation back into the schedule or discard weak probes. */
static int drift_sweep(int khz, int rounds)
{
    long mhz = (khz + 500) / 1000;
    esp_sdr_fofs_khz = khz - mhz * 1000;
    int rc = esp_sdr_set_freq(mhz);
    if (rc) return rc;
    sdr_sleep_ms(2);
    struct stats s = {0};
    uint64_t base = sdr_cycles64(), seed = 0;
    struct pss_cand ref = {0};
    for (int i = 0; i < rounds * phases; ++i) {
        uint64_t t, phase = (i % phases) * 17ULL * ms / 20 + ((i/phases)&1) * 17ULL * ms / 40;
        struct esp_sdr_rx_burst b;
        if (!capture(&s, next_at(base + phase, frame_cycles), false, &b, &t)) continue;
        int n = cs_decimate(b.words, burst_n, 0, g_x0);
        struct pss_hit h;
        pss_search(g_x0, n, CS_SHIFTS_WIDE, &h);
        ref = h.cand[h.best][0];
        if (ref.metric < CS_PSS_MIN) continue;
        pss_refine(g_x0, n, &ref);
        if (ref.metric < CS_PSS_MIN || fabsf(ref.cfo_hz) > 50000) continue;
        seed = t + (uint64_t)(ref.pos * CS_DEC + CS_DEC - 1) * (us / 16);
        break;
    }
    if (!seed) {
        printf("SWEEP no_seed errors=%d\n",s.errors);
        return s.errors ? s.last_error : 0;
    }
    /* Center the expected useful symbol in the 1.024 ms window. */
    const int center = (burst_n / CS_DEC - CS_PSS_LEN) / 2;
    const int seconds[] = {0, 1, 2, 4, 7};
    uint64_t start = next_at(seed - center * us, frame_cycles);
    printf("SEED metric=%.4f cfo=%.1f ppb=%ld center=%d\n",ref.metric,ref.cfo_hz,
           (long)esp_sdr_get_freq_corr_ppb(),center);
    start = next_at(start,frame_cycles);
    for (unsigned i = 0; i < sizeof(seconds)/sizeof(seconds[0]); i++) {
        uint64_t at = start + seconds[i] * 1000ULL * ms;
        uint64_t now = sdr_cycles64();
        if (at > now + 6 * ms) sdr_sleep_ms((at - now) / ms - 5);
        /* Three separate frame opportunities per epoch expose outliers and fading. */
        for (int j = 0; j < 3; ++j) {
            uint64_t t;
            at = next_at(at, frame_cycles);
            struct esp_sdr_rx_burst b;
            if (!capture(&s, at, false, &b, &t)) {
                printf("MISS sec=%d rep=%d rc=%d\n",seconds[i],j,s.last_error);
                continue;
            }
            int n = cs_decimate(b.words, burst_n, 0, g_x0);
            int pos, other;
            float score = drift_peak(g_x0,n,ref.nid2,ref.cfo_hz,&pos);
            float control = drift_peak(g_x0,n,(ref.nid2+1)%3,ref.cfo_hz,&other);
            int64_t residual = (int64_t)t - (int64_t)at + (pos-center)*us + (CS_DEC-1)*(us/16);
            printf("LAG sec=%d rep=%d ms=%ld cycles=%ld metric=%.5f ctrl=%.5f pos=%d edge=%d\n",
                seconds[i],j,(long)((at-start)/ms),(long)residual,score,control,pos,
                pos < n-CS_PSS_LEN-pos ? pos : n-CS_PSS_LEN-pos);
        }
    }
    printf("SWEEP errors=%d\n",s.errors);
    return s.errors ? s.last_error : 0;
}
