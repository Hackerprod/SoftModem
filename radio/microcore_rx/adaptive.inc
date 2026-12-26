/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include "adapt_clock.h"
#include "adapt_gate.h"

/* Keep the nominal LTE grid separate from the predicted receiver phase. */
static int64_t adapt_deadline;
static bool adapt_expired(struct stats *s)
{
    if (esp_timer_get_time() < adapt_deadline) return false;
    failure(s, -ETIMEDOUT);
    return true;
}

/* Evaluate a reference before fitting it. A failed probe never updates the model. */
static void adapt_probe(struct stats *s, const struct group *g, adapt_clock_t *clock,
                        uint64_t at, int sec)
{
    double first_error=0;
    int pending=0;
    for (int attempt=0;attempt<2;attempt++) {
        if (attempt) {
            at=next_at(at+frame_cycles,frame_cycles);
            if (at<sdr_cycles64()+4*ms) at+=frame_cycles;
            if (at-g->origin > (uint64_t)(1000*sec+950)*ms) break;
        }
        double age = (double)(at-g->origin)/(1000*ms);
        double prediction = adapt_predict(clock,age);
        int64_t center = (burst_n/CS_DEC-CS_PSS_LEN)/2;
        uint64_t request = (uint64_t)((int64_t)at + llround(prediction*us) + 104000 - center*us);
        struct esp_sdr_rx_burst b;
        uint64_t t;
        if (!capture(s,request,false,&b,&t)) {
            printf("REF sec=%d status=capture\n",sec);
            return;
        }
        int n=cs_decimate(b.words,burst_n,0,g_x0);
        struct pss_hit h;
        pss_search(g_x0,n,CS_SHIFTS_WIDE,&h);
        if (h.cand[h.best][0].metric < CS_PSS_MIN) {
            pending=0;
            continue;
        }
        int m=cs_decimate(b.words,burst_n,CS_DEC/2,g_x1);
        struct sss_global_diag gd;
        sss_global_detect(g_x0,n,g_x1,m,&h,&gd);
        struct cs_ident id={0};
        int quality=adapt_candidate(&gd,g->pci,&id);
        printf("PROBE sec=%d try=%d quality=%d same=%d sf=%d metric=%.3f second=%.3f\n",
               sec,attempt,quality,gd.winner[1].pci==g->pci,gd.winner[1].sss.sf,
               gd.winner[1].sss.metric,gd.winner[1].sss.second);
        if (quality<0) {
            printf("REF sec=%d status=identity\n",sec);
            return;
        }
        if (!quality) {pending=0; continue;}
        int raw=(id.half?CS_DEC/2:0)+CS_DEC*id.pss.pos+CS_DEC-1;
        double observed=((int64_t)t-(int64_t)at+raw*(us/16)-104000)/(double)us;
        if (quality==1) {
            double innovation=observed-prediction;
            if (fabs(innovation)>=2) {pending=0; continue;}
            if (!attempt) {first_error=innovation;pending=1;continue;}
            if (!pending || fabs(first_error-innovation)>=2) break;
        }
        double before=clock->ppb;
        int accepted=adapt_update(clock,age,observed);
        printf("REF sec=%d status=%s quality=%d age=%.3f phase=%.4f predicted=%.4f error=%.4f before=%.1f after=%.1f\n",
               sec,accepted?"ok":"outlier",quality,age,observed,prediction,observed-prediction,before,clock->ppb);
        return;
    }
    printf("REF sec=%d status=unconfirmed\n",sec);
}

/* One independent history per physical schedule and predictor, per observation window. */
static void adapt_windows(struct stats *s,struct group g,float residual_cfo,int ppb)
{
    adapt_clock_t clock;
    adapt_init(&clock,ppb);
    int last=0;
    for (int sec=1;sec<=70;sec++) {
        bool measure=sec%5==0;
        if (!measure && sec%5!=1 && sec%5!=3) continue;
        if (adapt_expired(s)) return;
        if (!measure && delay_ms_rx==-6 && sec>=21 && sec<41) {
            printf("REF sec=%d status=withheld\n",sec);
            continue;
        }
        uint64_t target=g.origin+(uint64_t)sec*1000*ms;
        int64_t remain=(int64_t)target-(int64_t)sdr_cycles64();
        if (remain<5*ms) {
            printf("LATE sec=%d\n",sec);
            continue;
        }
        if (remain>10*ms) sdr_sleep_ms(remain/ms-9);
        /* Leave enough lead even for negative corrections late in the run. */
        uint64_t at=next_at(target,frame_cycles);
        if (at<sdr_cycles64()+4*ms) at+=frame_cycles;
        if (!measure) {
            double prior=clock.last_seconds;
            adapt_probe(s,&g,&clock,at,sec);
            if (prior!=clock.last_seconds) last=sec;
            continue;
        }
        struct mib_branch br[2][2]={0};
        printf("WINDOW sec=%d ppb=%.1f age=%d\n",sec,clock.ppb,sec-last);
        for (int j=0;j<8;j++) {
            if (adapt_expired(s)) return;
            int a=(j^(j>>1)^(sec/5))&1;
            at=next_at(target,frame_cycles);
            if (at<sdr_cycles64()+4*ms) at+=frame_cycles;
            uint64_t dt=at-g.origin;
            double age=dt/(double)(1000*ms);
            int64_t shift[2]={llround(age*ppb*us/1000.0),llround(adapt_predict(&clock,age)*us)};
            uint64_t scheduled=(uint64_t)((int64_t)at+shift[a]-20*us);
            uint64_t t;
            struct esp_sdr_rx_burst b;
            if (!capture(s,scheduled,false,&b,&t)) {
                printf("DROP sec=%d cap=%d rc=%d\n",sec,a,s->last_error);
                continue;
            }
            int status[2];
            for (int k=0;k<2;k++) {
                int h=k^(j&1);
                struct mib_branch *r=&br[a][h];
                int old=r->valid,rejected=r->reject;
                uint64_t predicted=(uint64_t)((int64_t)at+shift[h]);
                decode_branch(s,r,2,b.words,at,t,g.origin,predicted,dt/frame_cycles,residual_cfo);
                status[h]=r->reject>rejected?-1:r->valid-old;
            }
            printf("BUF sec=%d frame=%ld cap=%d shift=%ld/%ld offset=%ld valid=%d/%d\n",
                sec,(long)(dt/frame_cycles),a,(long)shift[0],(long)shift[1],
                (long)((int64_t)t-(int64_t)at),status[0],status[1]);
        }
        for(int a=0;a<2;a++) for(int h=0;h<2;h++) {
            struct mib_branch *r=&br[a][h];
            printf("ARM sec=%d cap=%d pred=%d dec=%d reject=%d cp=%d crc=%d valid=%d coherent=%d inter=%d neg=%d confirmed=%d rb=%d ports=%d errors=%d\n",
                sec,a,h,r->count,r->reject,r->cp_locked,r->crc,r->valid,r->coherent,
                r->interblock,r->negative,r->confirmed,r->nprb,r->ports,r->errors);
        }
    }
}
