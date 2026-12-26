/* Compare one early public decode with the normal path on the same buffer. */
extern void sched_save(void);
extern void sched_restore(void);
static unsigned probe_pairs, probe_diff, probe_errors, probe_valid;
static struct {
    struct cfi_pair vote, raw;
    int rc, grant, len, parsed;
    unsigned a, b, before, retries;
    uint8_t payload[128];
    bool ready;
} probe;

/* Compare each field exactly without depending on structure padding. */
static bool probe_same(const struct cfi_pair *x, const struct cfi_pair *y)
{
    return x->value == y->value && x->control == y->control &&
           !memcmp(&x->score, &y->score, sizeof(x->score)) &&
           !memcmp(&x->margin, &y->margin, sizeof(x->margin)) &&
           !memcmp(&x->control_score, &y->control_score, sizeof(x->control_score));
}

/* Parse without invoking the normal field collector or retaining references. */
static int probe_parse(const uint8_t *data, int len)
{
    if (len <= 0 || (size_t)len > sizeof(probe.payload)) return -1;
    struct sib_stream stream;
    int status = sib_read(&stream, data, len * 8, NULL, NULL);
    discard(&stream, sizeof(stream));
    return status;
}

/* Disable both accumulation windows and isolate all PHY accounting. */
static void probe_fast(const uint32_t *words, int cp, float cfo)
{
    if (probe.ready) probe_errors++;
    discard(&probe, sizeof(probe));
    float saved_cfo = esp_sdr_dl_get_cfo();
    int saved_slot = window_slot, saved_grant = si_used_cfi;
    struct cfi_pair saved_raw = unscaled;
    sched_save();
    window_slot = 0;
    probe.before = fallback;
    esp_sdr_dl_set_cfo(cfo);
    probe.rc = esp_sdr_cfi4(words, burst_n, cp, &probe.vote);
    if (!probe.rc) probe.raw = unscaled;
    esp_sdr_dl_set_cfo(cfo);
    probe.len = esp_sdr_si_from_capture(words, burst_n, cp, 5,
                                        probe.payload, sizeof(probe.payload));
    probe.grant = si_used_cfi >= 1 && si_used_cfi <= 3 ? si_used_cfi : 0;
    probe.a = batch_mask(words, burst_n, cp, cfo, 5, &probe.retries);
    probe.b = batch_mask(words, burst_n, cp, cfo, 6, &probe.retries);
    probe.parsed = probe_parse(probe.payload, probe.len);
    sched_restore();
    esp_sdr_dl_set_cfo(saved_cfo);
    window_slot = saved_slot;
    si_used_cfi = saved_grant;
    unscaled = saved_raw;
    discard(&saved_raw, sizeof(saved_raw));
    probe.ready = true;
}

/* A failed CFI call leaves the previous raw vote untouched. It is not a result.
 * Count execution errors separately from disagreement and parser acceptance. */
static void probe_check(int rc, const struct cfi_pair *vote, int g, int len,
                        const uint8_t *payload, unsigned a, unsigned b)
{
    if (!probe.ready) {
        probe_errors++;
        return;
    }
    probe_pairs++;
    bool oversized = len > (int)sizeof(probe.payload) ||
                     probe.len > (int)sizeof(probe.payload);
    bool different = rc != probe.rc || !probe_same(&probe.vote, vote) ||
                     (!rc && !probe_same(&probe.raw, &unscaled)) ||
                     g != probe.grant || len != probe.len || oversized ||
                     (len > 0 && memcmp(probe.payload, payload, (size_t)len)) ||
                     probe.parsed != probe_parse(payload, len) ||
                     a != probe.a || b != probe.b || fallback - probe.before != probe.retries;
    probe_diff += different;
    probe_errors += oversized || rc || probe.rc || len < 0 || probe.len < 0 ||
                    ((a | b | probe.a | probe.b) & 8U);
    probe_valid += probe.parsed == 0;
    discard(&probe, sizeof(probe));
}
