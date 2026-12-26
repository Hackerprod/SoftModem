/* SPDX-License-Identifier: AGPL-3.0-or-later */
#pragma once

/* The single RX worker owns these counters. Only the first joint part collects. */
struct acq_bin {
    int attempts, capture, pss, none, layout, sf5, veto, sf0;
    int empty, low_metric, low_margin, low_pss, cfo, other_layout, other_sf;
};
struct probe_diag {
    int attempts, capture, pss, identity, mismatch, weak_pss, cfo, metric, margin;
    int no_prior, waiting, innovation, disagreement, ok, outlier, budget;
};
static struct acq_bin acq_bins[phases][2];
static struct probe_diag probe_counts;

static inline bool acq_enabled(void)
{
    return joint_active && delay_ms_rx == -7;
}

/* Winner flags overlap and never determine the outcome of the selected arm. */
static void acq_selection(struct acq_bin *b, const struct sss_global_diag *gd)
{
    const struct cs_ident *id = &gd->selected[1];
    if (id->sss.metric <= 0) {
        const struct cs_ident *w = &gd->winner[1];
        b->none++;
        if (w->sss.metric <= 0) {
            b->empty++;
            return;
        }
        b->low_metric += w->sss.metric < CS_SSS_MIN;
        b->low_margin += w->sss.metric < 1.8f * w->sss.second;
        b->low_pss += w->pss.metric < CS_PSS_MIN;
        b->cfo += fabsf(w->pss.cfo_hz) > 50000;
        b->other_layout += w->sss.layout != CS_FDD_NORMAL;
        b->other_sf += w->sss.sf != 0;
    } else if (id->sss.layout != CS_FDD_NORMAL) b->layout++;
    else if (id->sss.sf == 5) b->sf5++;
    else if (id->sss.sf != 0 || !gd->accepted[1]) b->veto++;
    else b->sf0++;
}

/* Report the first failed weak gate in adapt_candidate order. */
static void acq_weak(const struct cs_ident *w, int pci)
{
    if (w->pci != pci || w->sss.sf != 0 || w->sss.layout != CS_FDD_NORMAL)
        probe_counts.mismatch++;
    else if (!(w->pss.metric >= CS_PSS_MIN)) probe_counts.weak_pss++;
    else if (!(fabsf(w->pss.cfo_hz) <= 50000)) probe_counts.cfo++;
    else if (!(w->sss.metric >= CS_SSS_WEAK)) probe_counts.metric++;
    else probe_counts.margin++;
}

/* Budget stops precede capture and are excluded from physical attempts. */
static void acq_dump(void)
{
    if (!acq_enabled()) return;
    int attempts = 0, accounted = 0;
    for (int i = 0; i < phases; i++) for (int p = 0; p < 2; p++) {
        const struct acq_bin *b = &acq_bins[i][p];
        attempts += b->attempts;
        accounted += b->capture + b->pss + b->none + b->layout + b->sf5 + b->veto + b->sf0;
        printf("ACQ phase=%d parity=%d attempts=%d capture=%d pss_low=%d none=%d layout=%d sf5=%d veto=%d sf0=%d\n",
               i,p,b->attempts,b->capture,b->pss,b->none,b->layout,b->sf5,b->veto,b->sf0);
        if (b->none)
            printf("WIN phase=%d parity=%d none=%d empty=%d metric=%d margin=%d pss=%d cfo=%d layout=%d sf5=%d\n",
                   i,p,b->none,b->empty,b->low_metric,b->low_margin,b->low_pss,b->cfo,b->other_layout,b->other_sf);
    }
    printf("ACQ_TOTAL attempts=%d accounted=%d\n",attempts,accounted);
    const struct probe_diag *r = &probe_counts;
    int total = r->capture + r->pss + r->identity + r->mismatch + r->weak_pss + r->cfo +
                r->metric + r->margin + r->no_prior + r->waiting + r->innovation +
                r->disagreement + r->ok + r->outlier;
    printf("PROBE_TOTAL attempts=%d accounted=%d capture=%d pss_low=%d identity=%d mismatch=%d weak_pss=%d cfo=%d metric=%d margin=%d no_prior=%d waiting=%d innovation=%d disagreement=%d ok=%d outlier=%d budget=%d\n",
           r->attempts,total,r->capture,r->pss,r->identity,r->mismatch,r->weak_pss,r->cfo,
           r->metric,r->margin,r->no_prior,r->waiting,r->innovation,r->disagreement,r->ok,r->outlier,r->budget);
}
