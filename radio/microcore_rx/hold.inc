/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Physical capture timing and software start prediction vary independently.
 * SFN always uses the nominal frame grid. No estimator learns from test outcomes. */
static void hold_windows(struct stats *s, struct group g, float residual_cfo, int ppb)
{
    static const int ages[] = {1,2,4,7,15,30};
    for (int e=0; e<6; ++e) {
        uint64_t target = g.origin + (uint64_t)ages[e]*1000*ms;
        int64_t remain = (int64_t)target - (int64_t)sdr_cycles64();
        if (remain < 2*ms) {
            printf("LATE sec=%d behind_ms=%ld\n",ages[e],(long)(-remain/ms));
            continue;
        }
        if (remain > 7*ms) sdr_sleep_ms(remain/ms-6);
        struct mib_branch br[2][3] = {0};
        for (int j=0; j<8; ++j) {
            int a = (j ^ (j>>1) ^ e) & 1;
            uint64_t at = next_at(target,frame_cycles);
            int64_t dt = (int64_t)(at-g.origin);
            int64_t delta = (int64_t)llround((double)dt*ppb/1e9);
            uint64_t scheduled = (uint64_t)((int64_t)at + (a?delta:0) - 20*us);
            uint64_t t;
            struct esp_sdr_rx_burst b;
            if (!capture(s,scheduled,false,&b,&t)) {
                printf("DROP sec=%d cap=%d rc=%d\n",ages[e],a,s->last_error);
                continue;
            }
            int status[3], locks[3];
            for (int k=0;k<3;k++) {
                int h = (k+j)%3;
                struct mib_branch *r=&br[a][h];
                int old=r->valid, rejected=r->reject, locked=r->cp_locked;
                uint64_t predicted=(uint64_t)((int64_t)at + (h?delta:0));
                decode_branch(s,r,h==2 ? 0 : 2,b.words,at,t,g.origin,predicted,dt/frame_cycles,residual_cfo);
                status[h]=r->reject>rejected ? -1 : r->valid-old;
                locks[h]=r->cp_locked-locked;
            }
            printf("BUF sec=%d frame=%ld cap=%d delta=%ld offset=%ld valid=%d/%d/%d lock=%d/%d/%d\n",
                ages[e],(long)(dt/frame_cycles),a,(long)delta,(long)((int64_t)t-(int64_t)at),
                status[0],status[1],status[2],locks[0],locks[1],locks[2]);
        }
        for (int a=0;a<2;a++) for(int h=0;h<3;h++) {
            struct mib_branch *r=&br[a][h];
            printf("ARM sec=%d cap=%d pred=%d dec=%d reject=%d cp=%d crc=%d valid=%d coherent=%d inter=%d neg=%d confirmed=%d rb=%d ports=%d errors=%d\n",
                ages[e],a,h,r->count,r->reject,r->cp_locked,r->crc,r->valid,r->coherent,
                r->interblock,r->negative,r->confirmed,r->nprb,r->ports,r->errors);
        }
    }
}
