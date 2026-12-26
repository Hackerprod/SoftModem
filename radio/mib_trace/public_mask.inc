/* Public broadcast CFI probe. Keep this helper local to the decoder translation unit. */
unsigned public_mask(const uint32_t *words, int n, int start, float cfo, int sf)
{
    unsigned mask = 0;
    float saved_cfo;

    if (words == NULL || n <= 0 || start < 0 || (sf != 5 && sf != 6)) {
        return 1U << 3;
    }

    saved_cfo = esp_sdr_dl_get_cfo();
    for (int initial_cfi = 1; initial_cfi <= 3; ++initial_cfi) {
        struct esp_sdr_rar_dl_grant grant = {0};
        struct dl_control_crs control = {0};
        int cfi = initial_cfi;

        /* Each hypothesis sees the same capture position and CFO. */
        esp_sdr_dl_set_cfo(cfo);
        int ret = pdcch_dl_grant(words, n, start, sf, &cfi, 0xffff, &grant, &control);
        if (ret == 1) {
            mask |= 1U << (initial_cfi - 1);
        }
        if (ret < 0 || ret > 1 || cfi != initial_cfi) {
            mask |= 1U << 3;
        }

        /* Clear decoder outputs before leaving this hypothesis. */
        volatile unsigned char *grant_bytes = (volatile unsigned char *)&grant;
        volatile unsigned char *control_bytes = (volatile unsigned char *)&control;
        for (size_t i = 0; i < sizeof(grant); ++i) grant_bytes[i] = 0;
        for (size_t i = 0; i < sizeof(control); ++i) control_bytes[i] = 0;
    }
    esp_sdr_dl_set_cfo(saved_cfo);
    return mask;
}
