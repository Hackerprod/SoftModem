/* Paired CFO contrast counters; parsed SI payloads stay session-local in RAM. */
static int contrast_counts[3][4];
static int missing_cfo, equal_cfo, diff_cfo, alt_errors;
static int repeat_counts[2][3];
static uint8_t contrast_first[2][128];
static size_t contrast_first_size[2];

/* A repeated payload must come from a distinct opportunity on the same path. */
static void remember_parse(int branch, int len, const uint8_t *payload)
{
    if (len <= 0 || len > 128) return;
    int *repeat = repeat_counts[branch];
    if (!repeat[0]) {
        memcpy(contrast_first[branch], payload, (size_t)len);
        contrast_first_size[branch] = (size_t)len;
        repeat[0] = 1;
    } else if (contrast_first_size[branch] == (size_t)len &&
               memcmp(contrast_first[branch], payload, (size_t)len) == 0) {
        repeat[1]++;
    } else repeat[2]++;
}

/* Compare the original SI parse with one decode at the confirmed MIB CFO. */
static void contrast(const uint32_t *words, int start, float saved_cfo,
                     int grant, int len, int parsed, const uint8_t *payload)
{
    if (parsed) remember_parse(0, len, payload);
    if (!isfinite(saved_cfo) || !isfinite(si_mib_cfo)) {
        missing_cfo++;
        return;
    }
    if (saved_cfo == si_mib_cfo) {
        if (parsed) remember_parse(1, len, payload);
        equal_cfo++;
        return;
    }
    diff_cfo++;

    uint8_t buf[128] = {0};
    struct sib1_info info = {0};
    unsigned grants_before = public_grants;
    int old_cfi = si_used_cfi;

    esp_sdr_dl_set_cfo(si_mib_cfo);
    int alt_len = esp_sdr_si_from_capture(words, burst_n, start, 5, buf, sizeof(buf));
    int alt_grant = si_used_cfi >= 1 && si_used_cfi <= 3;
    int alt_parsed = alt_len > 0 && sib1_cell(buf, alt_len, &info) == 0;
    int alt_crc = alt_len > 0;
    /* Include both failures and successes in every paired denominator. */
    contrast_counts[0][grant + 2 * alt_grant]++;
    contrast_counts[1][(len > 0) + 2 * alt_crc]++;
    contrast_counts[2][parsed + 2 * alt_parsed]++;
    if (alt_parsed) remember_parse(1, alt_len, buf);
    if (alt_len < 0) alt_errors++;

    public_grants = grants_before;
    si_used_cfi = old_cfi;
    esp_sdr_dl_set_cfo(saved_cfo);
    discard(&info, sizeof(info));
    discard(buf, sizeof(buf));
}

/* Clear deferred public bytes and all paired counters after session reporting. */
static void clear_contrast(void)
{
    discard(contrast_first, sizeof(contrast_first));
    discard(contrast_first_size, sizeof(contrast_first_size));
    discard(contrast_counts, sizeof(contrast_counts));
    discard(repeat_counts, sizeof(repeat_counts));
    missing_cfo = equal_cfo = diff_cfo = alt_errors = 0;
}
