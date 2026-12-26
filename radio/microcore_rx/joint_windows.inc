/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Compare digital controls on identical ADC data. Observation never uses decoder outcomes. */
#include "joint_cp.h"
enum { JOINT_ARMS=7 };
static void joint_window(struct stats *s,struct group g,int sec,uint64_t target,
                         const adapt_clock_t *clock,int ppb)
{
    /* This workspace is exclusive to the serial RX worker. Keep it off the stack. */
    static struct mib_branch br[JOINT_ARMS];
    memset(br,0,sizeof(br));
    int joint_cp_start[JOINT_ARMS];
    double hz[JOINT_ARMS]={jf.initial,jf.slow,jf.fast,2*jf.initial-jf.fast,jf.fast,filtered_hz};
    printf("FILTER sec=%d count=%d init=%.3f slow=%.3f fast=%.3f phase=%.5f filtered=%.3f\n",
           sec,jf.count,jf.initial,jf.slow,jf.fast,jf.phase,filtered_hz);
    for (int j=0;j<4;j++) {
        if (adapt_expired(s)) return;
        /* Leave a full decode interval and serial drain time before the next probe. */
        if (sdr_cycles64()>target+750*ms) {
            printf("DROP sec=%d index=%d reason=budget\n",sec,j);
            break;
        }
        uint64_t at=lead_time(target,g.origin,clock,ppb);
        uint64_t dt=at-g.origin;
        double age=dt/(double)(1000*ms);
        double phase=adapt_predict(clock,age);
        uint64_t anchor=(uint64_t)((int64_t)at+llround(phase*us));
        struct esp_sdr_rx_burst b;
        uint64_t t;
        if (!capture(s,anchor-20*us,false,&b,&t)) {
            printf("DROP sec=%d index=%d rc=%d\n",sec,j,s->last_error);
            continue;
        }
        /* Estimate carrier from the same timing used by the first four arms. */
        int nominal=(int)lround(((int64_t)anchor-(int64_t)t)*0.064);
        int cp=-1,used=0;
        float rho2=0;
        bool locked=false;
        if (nominal>=0 && nominal<=640)
            cp=esp_sdr_dl_refine_cp_status(b.words,burst_n,nominal,224,false,&locked);
        hz[6]=(cp>=0 && cp<=640)?joint_cp(b.words,burst_n,cp,(float)jf.fast,&rho2,&used):jf.fast;
        char result[JOINT_ARMS+1]={0};
        int first=(j+4*(sec/5-1))%JOINT_ARMS;
        for(int k=0;k<JOINT_ARMS;k++) {
            int h=(first+k)%JOINT_ARMS;
            if(h==6 && !used) {
                result[h]='-';
                joint_cp_start[h]=-1;
                continue;
            }
            struct mib_branch *r=&br[h];
            int old=r->valid, reject=r->reject;
            uint64_t predicted=h==4?(uint64_t)((int64_t)at+llround((phase+jf.phase)*us)):anchor;
            decode_branch(s,r,2,b.words,at,t,g.origin,predicted,dt/frame_cycles,(float)hz[h]);
            result[h]=r->reject>reject?'x':r->valid>old?'1':'0';
            joint_cp_start[h]=last_cp;
        }
        printf("BUF sec=%d frame=%ld order=%d valid=%s cp=%d/%d/%d/%d/%d/%d/%d used=%d rho2=%.6f hz=%.2f\n",
               sec,(long)(dt/frame_cycles),first,result,joint_cp_start[0],joint_cp_start[1],joint_cp_start[2],
               joint_cp_start[3],joint_cp_start[4],joint_cp_start[5],joint_cp_start[6],used,rho2,hz[6]);
    }
    esp_sdr_dl_set_cfo((float)jf.initial);
    for(int i=0;i<JOINT_ARMS;i++) {
        sdr_sleep_ms(5);
        struct mib_branch *r=&br[i];
        printf("ARM sec=%d id=%d dec=%d reject=%d cp=%d crc=%d valid=%d coherent=%d inter=%d neg=%d confirmed=%d rb=%d ports=%d errors=%d\n",
               sec,i,r->count,r->reject,r->cp_locked,r->crc,r->valid,r->coherent,r->interblock,
               r->negative,r->confirmed,r->nprb,r->ports,r->errors);
    }
}
