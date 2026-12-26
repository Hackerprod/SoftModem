/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Keep only the normalized SF0 selector, without the legacy diagnostic passes. */

static int drift_pair(int khz, int rounds, int ppb)
{
    long mhz=(khz+500)/1000;
    esp_sdr_fofs_khz=khz-mhz*1000;
    int rc=esp_sdr_set_freq(mhz);
    if (rc) return rc;
    sdr_sleep_ms(2);
    struct stats s={0};
    struct group g={0};
    uint64_t base=sdr_cycles64();
    for (int i=0; i<rounds*phases; i++) {
        uint64_t t, phase=(i%phases)*17ULL*ms/20+((i/phases)&1)*17ULL*ms/40;
        struct esp_sdr_rx_burst b;
        if (!capture(&s,next_at(base+phase,frame_cycles),false,&b,&t)) continue;
        s.bursts++;
        int n=cs_decimate(b.words,burst_n,0,g_x0);
        struct pss_hit h;
        pss_search(g_x0,n,CS_SHIFTS_WIDE,&h);
        if (h.cand[h.best][0].metric < CS_PSS_MIN) continue;
        s.pss++;
        int m=cs_decimate(b.words,burst_n,CS_DEC/2,g_x1);
        struct sss_global_diag gd;
        sss_global_detect(g_x0,n,g_x1,m,&h,&gd);
        struct cs_ident id=gd.selected[1];
        if (!gd.accepted[1] || id.sss.layout!=CS_FDD_NORMAL || id.sss.sf!=0) continue;
        int raw=(id.half?CS_DEC/2:0)+CS_DEC*id.pss.pos+CS_DEC-1;
        g.origin=t+(uint64_t)raw*(us/16)-104000U;
        g.pci=id.pci;
        g.sum=id.pss.cfo_hz;
        g.count=1;
        break;
    }
    printf("PAIR acquired=%d bursts=%d pss=%d cfo=%.1f ppb=%d\n",g.count,s.bursts,s.pss,g.sum,ppb);
    if (g.count) {
        int32_t saved=esp_sdr_get_freq_corr_ppb();
        int32_t corr=lroundf(g.sum*1e6f/khz);
        rc=esp_sdr_set_freq_corr_ppb(saved-corr);
        if (rc) failure(&s,rc);
        else {
            sdr_sleep_ms(2);
            esp_sdr_dl_set_pci(g.pci);
            paired_windows(&s,g,g.sum-corr*1e-6f*khz,ppb);
        }
        esp_sdr_dl_set_cfo(0);
        esp_sdr_dl_set_pci(0);
        rc=esp_sdr_set_freq_corr_ppb(saved);
        if (rc) failure(&s,rc);
    }
    printf("END errors=%d stack=%u\n",s.errors,(unsigned)uxTaskGetStackHighWaterMark(NULL));
    return s.errors?s.last_error:0;
}
