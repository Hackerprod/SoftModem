/* Optional per-primary CFI windows. Input symbols are never shifted or padded. */
int window_slot;
int window_counts[3][9];
int window_bad;
static float window_soft[3][32];
static int window_seen[3], window_group[3];

/* Record one primary's raw soft values and evaluate complete fixed windows. */
static void window_add(const float soft[32])
{
    if (window_slot < 1 || window_slot > 36 || !soft) return;
    int index = window_slot - 1;
    for (int i = 0; i < 32; i++) {
        if (!isfinite(soft[i])) {
            window_bad++;
            return;
        }
    }
    /* Each group is anchored to scheduled slots, including missed captures. */
    for (int group = 0; group < 3; group++) {
        int width = group == 0 ? 1 : (group == 1 ? 4 : 12);
        int block = 1 + index / width;
        float *averaged = window_soft[group];
        if (window_group[group] != block) {
            window_group[group] = block;
            window_seen[group] = 0;
            memset(averaged, 0, 32 * sizeof(float));
        }
        window_seen[group]++;
        for (int j = 0; j < 32; j++) averaged[j] += soft[j] / width;
        if ((index + 1) % width || window_seen[group] != width) continue;

        float score5, margin5, score6, margin6;
        int vote = cfi_vote(averaged, 5, &score5, &margin5);
        int control = cfi_vote(averaged, 6, &score6, &margin6);
        int *counts = window_counts[group];
        counts[0]++;
        counts[6] += (int)lroundf(score5 * 1000.0f);
        counts[7] += (int)lroundf(margin5 * 1000.0f);
        counts[8] += (int)lroundf(score6 * 1000.0f);
        if (control > 0) counts[1]++;
        else if (vote <= 0) counts[2]++;
        else if (vote <= 3) counts[2 + vote]++;

        volatile float *wipe = averaged;
        for (int j = 0; j < 32; j++) wipe[j] = 0;
    }
}

/* Erase all retained soft data and counts after the report is emitted. */
void window_reset(void)
{
    /* Use byte access to clear the entire multidimensional objects. */
    volatile unsigned char *samples = (volatile unsigned char *)&window_soft;
    for (size_t i = 0; i < sizeof(window_soft); i++) samples[i] = 0;
    volatile unsigned char *counts = (volatile unsigned char *)&window_counts;
    for (size_t i = 0; i < sizeof(window_counts); i++) counts[i] = 0;
    volatile int *seen = window_seen;
    for (int i = 0; i < 3; i++) seen[i] = window_group[i] = 0;
    window_slot = window_bad = 0;
}
