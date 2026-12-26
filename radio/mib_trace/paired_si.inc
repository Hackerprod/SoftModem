/* Paired public SI decision counters; no payload bytes are exported. */
static int paired[2][4][6];
static int chosen[2][4][4];
static int first_payload, equal_payload, different_payload;
static uint8_t first_payload_bytes[128];
static size_t first_payload_size;
extern int si_used_cfi;

/* Count each capture at all, grant, payload, and successful parse stages. */
static int paired_si(const uint32_t *words, int start, uint8_t *payload,
                     size_t capacity, int retry)
{
    struct cfi_pair result;
    struct sib1_info info = {0};
    int attempt = retry != 0;
    float saved_cfo = esp_sdr_dl_get_cfo();
    int voted = esp_sdr_cfi4(words, burst_n, start, &result) == 0;
    esp_sdr_dl_set_cfo(saved_cfo);
    int len = esp_sdr_si_from_capture(words, burst_n, start, 5, payload, capacity);
    /* A control grant may exist even when transport decoding fails. */
    int grant = si_used_cfi >= 1 && si_used_cfi <= 3;
    int parsed = len > 0 && sib1_cell(payload, len, &info) == 0;
    int outcome = 0;
    if (!voted) outcome = 0;
    else if (result.control) outcome = 1;
    else if (!result.value) outcome = 2;
    else if (!grant) outcome = 5;
    else outcome = result.value == si_used_cfi ? 3 : 4;
    for (int stage = 0; stage < 4; stage++) {
        if (stage == 1 && !grant) continue;
        if (stage == 2 && len <= 0) continue;
        if (stage == 3 && !parsed) continue;
        paired[attempt][stage][outcome]++;
        chosen[attempt][stage][si_used_cfi >= 0 && si_used_cfi < 4 ? si_used_cfi : 0]++;
    }
    if (parsed) {
        if (!first_payload) {
            if ((size_t)len <= sizeof(first_payload_bytes)) {
                memcpy(first_payload_bytes, payload, (size_t)len);
                first_payload_size = (size_t)len;
                first_payload = 1;
            }
        } else if (first_payload_size == (size_t)len &&
                   memcmp(first_payload_bytes, payload, (size_t)len) == 0) {
            equal_payload++;
        } else {
            different_payload++;
        }
    }
    discard(&info, sizeof(info));
    return len;
}

/* Clear retained public payload and every session-local counter. */
static void clear_pair(void)
{
    discard(first_payload_bytes, sizeof(first_payload_bytes));
    discard(paired, sizeof(paired));
    discard(chosen, sizeof(chosen));
    first_payload = equal_payload = different_payload = 0;
    first_payload_size = 0;
}
