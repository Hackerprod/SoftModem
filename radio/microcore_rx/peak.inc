/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Same score as cs_pss_peak, retaining the lag of the maximum. */
float drift_peak(const float *x, int n, int root, float cfo, int *lag)
{
    float sums[nblk][2], best = 0;
    *lag = -1;
    for (int j = 0; j + CS_PSS_LEN <= n; ++j) {
        float energy = block_sums(x + 2 * j, root, cfo, sums);
        float value = block_metric(sums, energy);
        if (value > best) { best = value; *lag = j; }
    }
    return best;
}
