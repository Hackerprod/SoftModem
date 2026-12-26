/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Only the CPU1 worker owns this RAM session. No SIM data is used or retained. */
static struct {
    int expected, khz, rounds, seed, last;
    int32_t saved;
    int64_t expires;
    struct group g;
    float residual;
    adapt_clock_t clock;
} session;

static int finish_session(void)
{
    if (!session.expected) return 0;
    esp_sdr_dl_set_cfo(0);
    esp_sdr_dl_set_pci(0);
    int rc=esp_sdr_set_freq_corr_ppb(session.saved);
    memset(&session,0,sizeof(session));
    return rc;
}

/* Ensure both physical schedules have lead even when a correction exceeds 5 ms. */
static uint64_t lead_time(uint64_t target, uint64_t origin, const adapt_clock_t *clock, int seed)
{
    uint64_t at=next_at(target,frame_cycles);
    double age=(at-origin)/(double)(1000*ms);
    double early=fmin(0.0,fmin(adapt_predict(clock,age),age*seed/1000.0));
    uint64_t limit=sdr_cycles64()+3*ms+(uint64_t)ceil(-early*us);
    if(at<limit) at+=((limit-at+frame_cycles-1)/frame_cycles)*frame_cycles;
    return at;
}
