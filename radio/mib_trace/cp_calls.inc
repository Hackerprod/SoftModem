/* Paired CP/CRS SI outcomes, with branch order alternated by slot parity. */
static int cp_pairs[2][2][3][4];
static int cp_chosen[2][4];
static int cp_errors[2];
static int cp_votes[2];
extern int si_used_cfi;
extern int window_slot;
extern int window_lane;

/* Compare the supplied start and CP start on identical words and CFO. */
static void cp_compare(const uint32_t *words, int cp, int start,
                       float cfo, int slot)
{
    uint8_t buf[128] = {0};
    struct cfi_pair vote;
    struct sib1_info info = {0};
    int order[2] = {(slot - 1) % 2, 1 - ((slot - 1) % 2)};
    int success[2][3] = {{0}};
    int saved_cfi = si_used_cfi;
    float prior = esp_sdr_dl_get_cfo();
    extern unsigned public_grants;
    unsigned before = public_grants;
    for (int n = 0; n < 2; n++) {
        int branch = order[n];
        int at = branch ? cp : start;
        esp_sdr_dl_set_cfo(cfo);
        window_lane = branch;
        window_slot = slot;
        int voted = esp_sdr_cfi4(words, burst_n, at, &vote) == 0;
        window_slot = 0;
        if (voted && !vote.control && vote.value >= 1 && vote.value <= 3)
            cp_votes[branch]++;
        esp_sdr_dl_set_cfo(cfo);
        int len = esp_sdr_si_from_capture(words, burst_n, at, 5, buf, sizeof(buf));
        if (len < 0) cp_errors[branch]++;
        /* Grant decoding precedes transport CRC and the separate PCFICH vote. */
        int chosen = si_used_cfi >= 1 && si_used_cfi <= 3 ? si_used_cfi : 0;
        cp_chosen[branch][chosen]++;
        success[branch][0] = chosen != 0;
        success[branch][1] = len > 0;
        if (len > 0) {
            success[branch][2] = sib1_cell(buf, len, &info) == 0;
            if (success[branch][2]) remember_parse(branch, len, buf);
        }
        public_grants = before;
        si_used_cfi = saved_cfi;
        discard(&info, sizeof(info));
        discard(buf, sizeof(buf));
    }
    int pair = start != cp;
    int parity = (slot - 1) % 2;
    for (int stage = 0; stage < 3; stage++) {
        int code = success[0][stage] + 2 * success[1][stage];
        cp_pairs[pair][parity][stage][code]++;
    }
    si_used_cfi = saved_cfi;
    window_slot = 0;
    esp_sdr_dl_set_cfo(prior);
}
