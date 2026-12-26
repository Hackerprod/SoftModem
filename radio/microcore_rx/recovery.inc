/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Absolute receiver phase in us against nominal seconds. Only SF5 updates it. */
typedef struct { double age, phase, hz; } recovery_point_t;
static struct {
    recovery_point_t points[5];
    int count;
    bool active;
    double ppm, bias;
} rec;

/* Train on three epochs and leave the last two out. A failed validation
 * advances the observation history but never replaces the previous model. */
static const char *recovery_add(double age,double phase,double hz)
{
    recovery_point_t *p=rec.points;
    if (rec.count && age<=p[rec.count-1].age) return "epoch";
    if (rec.count==5) {
        memmove(p,p+1,4*sizeof(*p));
        rec.count--;
    }
    p[rec.count++]=(recovery_point_t){age,phase,hz};
    if (rec.count<5) return "pending";
    double work[3];
    int n=0;
    for (int j=1;j<3;j++) for (int i=0;i<j;i++)
        work[n++]=(p[j].phase-p[i].phase)/(p[j].age-p[i].age);
    double ppm=adapt_median(work,3);
    if (!isfinite(ppm) || fabs(ppm)>30) return "range";
    for (int i=0;i<3;i++) work[i]=p[i].phase-ppm*p[i].age;
    double bias=adapt_median(work,3);
    for (int j=1;j<5;j++) for (int i=0;i<j;i++) {
        if (fabs(p[j].hz-p[i].hz)>=7000) return "delta";
        if (fabs((p[j].phase-p[i].phase)-ppm*(p[j].age-p[i].age))>=2) return "pair";
    }
    for (int i=3;i<5;i++)
        if (fabs(p[i].phase-(bias+ppm*p[i].age))>=2) return "holdout";
    rec.ppm=ppm;
    rec.bias=bias;
    rec.active=true;
    return "fit";
}

/* Track the full probe time through the S5 write, independently of rival resets.
 * Reserve 650 ms for the measured 570 ms path and 25 ms for guard and UART. */
static int64_t recovery_max;

/* The incoming grid already contains the SF5 half-frame displacement. */
static void recovery_probe(struct stats *s,const struct group *g,const adapt_clock_t *clock,
                           uint64_t at,int sec)
{
    double age=(at-g->origin)/(double)(1000*ms);
    double base=adapt_predict(clock,age);
    int64_t center=(burst_n/CS_DEC-CS_PSS_LEN)/2;
    uint64_t request=(uint64_t)((int64_t)at+llround(base*us)+104000-center*us);
    int64_t target=(int64_t)g->origin+(int64_t)sec*1000*ms;
    int64_t limit=target+(1000-5-20)*ms;
    int64_t budget=recovery_max>650*ms?recovery_max:650*ms;
    if ((int64_t)at<target || (int64_t)at>=target+1000*ms ||
        limit-(int64_t)request<budget) {
        printf("LATE sec=%d reason=s5_budget at=%llu request=%llu budget=%lld\n",
               sec,(unsigned long long)at,(unsigned long long)request,(long long)budget);
        return;
    }
    struct esp_sdr_rx_burst b;
    uint64_t t;
    if (!capture(s,request,false,&b,&t)) {
        printf("DROP sec=%d probe=5 rc=%d\n",sec,s->last_error);
        return;
    }
    struct pss_hit h;
    int n=cs_decimate(b.words,burst_n,0,g_x0);
    pss_search(g_x0,n,CS_SHIFTS_WIDE,&h);
    const char *status="pss";
    struct cs_ident id={0};
    int raw=0;
    double phase=0;
    if (h.cand[h.best][0].metric>=CS_PSS_MIN) {
        struct sss_global_diag gd;
        int m=cs_decimate(b.words,burst_n,CS_DEC/2,g_x1);
        sss_global_detect(g_x0,n,g_x1,m,&h,&gd);
        id=gd.selected[1];
        status="none";
        if (id.sss.metric>0) {
            raw=(id.half?CS_DEC/2:0)+CS_DEC*id.pss.pos+CS_DEC-1;
            phase=((int64_t)t-(int64_t)at+raw*(us/16)-104000)/(double)us;
            if (id.pci!=g->pci) {
                memset(&rec,0,sizeof(rec));
                status="rival";
            } else if (id.sss.layout!=CS_FDD_NORMAL || id.sss.sf!=5) status="layout";
            else if (!(fabs(id.pss.cfo_hz-jf.initial)<7000)) status="cfo";
            else status=recovery_add(age,phase,id.pss.cfo_hz);
        }
    }
    printf("S5 sec=%d at=%llu t=%llu raw=%d age=%.17g phase=%.17g base=%.17g hz=%.9g init=%.17g pci=%d target=%d sf=%d fdd=%d metric=%.9g status=%s count=%d active=%d ppm=%.17g bias=%.17g\n",
           sec,(unsigned long long)at,(unsigned long long)t,raw,age,phase,base,
           id.pss.cfo_hz,jf.initial,id.pci,g->pci,id.sss.sf,id.sss.layout==CS_FDD_NORMAL,
           id.sss.metric,status,rec.count,rec.active,rec.ppm,rec.bias);
    int64_t end=(int64_t)sdr_cycles64();
    int64_t elapsed=end-(int64_t)request;
    if (elapsed>recovery_max) recovery_max=elapsed;
    printf("S5_TIME sec=%d request=%llu end=%lld cycles=%lld budget=%lld\n",
           sec,(unsigned long long)request,(long long)end,(long long)elapsed,(long long)budget);
    if (elapsed>budget || end>limit)
        printf("LATE sec=%d reason=s5_overrun\n",sec);
}

/* Two independent histories on the same four buffers, with identical CFO. */
static void recovery_window(struct stats *s,struct group g,int sec,uint64_t target,
                            const adapt_clock_t *clock,int ppb)
{
    static struct mib_branch br[2];
    memset(br,0,sizeof(br));
    for (int j=0;j<4;j++) {
        if (adapt_expired(s)) return;
        if (sdr_cycles64()>target+750*ms) {
            printf("DROP sec=%d index=%d reason=budget\n",sec,j);
            break;
        }
        uint64_t at=lead_time(target,g.origin,clock,ppb);
        uint64_t dt=at-g.origin;
        double age=dt/(double)(1000*ms);
        double base=adapt_predict(clock,age);
        double alt=rec.active?rec.bias+rec.ppm*age:base;
        int64_t pred[2]={(int64_t)at+llround(base*us),(int64_t)at+llround(alt*us)};
        uint64_t request=(uint64_t)((pred[0]+pred[1])/2-20*us);
        struct esp_sdr_rx_burst b;
        uint64_t t;
        if (!capture(s,request,false,&b,&t)) {
            printf("DROP sec=%d index=%d rc=%d\n",sec,j,s->last_error);
            continue;
        }
        int start[2], cp[2]={-1,-1};
        bool covered=true;
        for (int i=0;i<2;i++) {
            start[i]=(int)lround((pred[i]-(int64_t)t)*0.064);
            if (start[i]<0 || start[i]>640) covered=false;
        }
        char valid[3]="--";
        int first=(j+sec/5-1)&1;
        if (covered) for (int k=0;k<2;k++) {
            int i=first^k;
            struct mib_branch *r=&br[i];
            int old=r->valid, rejected=r->reject;
            decode_branch(s,r,2,b.words,at,t,g.origin,(uint64_t)pred[i],dt/frame_cycles,(float)jf.initial);
            cp[i]=last_cp;
            valid[i]=r->reject>rejected?'x':r->valid>old?'1':'0';
        }
        printf("BUF sec=%d frame=%ld order=%d at=%llu t=%llu request=%llu pred=%lld/%lld start=%d/%d cp=%d/%d active=%d covered=%d valid=%s hz=%.17g base=%.17g\n",
               sec,(long)(dt/frame_cycles),first,(unsigned long long)at,(unsigned long long)t,
               (unsigned long long)request,(long long)pred[0],(long long)pred[1],
               start[0],start[1],cp[0],cp[1],rec.active,covered,valid,jf.initial,base);
    }
    esp_sdr_dl_set_cfo((float)jf.initial);
    for (int i=0;i<2;i++) {
        sdr_sleep_ms(5);
        struct mib_branch *r=&br[i];
        printf("ARM sec=%d id=%d dec=%d reject=%d cp=%d crc=%d valid=%d coherent=%d inter=%d neg=%d confirmed=%d rb=%d ports=%d errors=%d\n",
               sec,i,r->count,r->reject,r->cp_locked,r->crc,r->valid,r->coherent,r->interblock,
               r->negative,r->confirmed,r->nprb,r->ports,r->errors);
    }
}
