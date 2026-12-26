/* Public SI diagnostics. Retain one reference in RAM only during each sweep. */
#include "sib_uper.h"
#include "sib_vectors.h"
#include "cfi_iq_vectors.h"
extern int l0_counts[3][9], l1_counts[3][9], l0_bad, l1_bad, window_slot, si_used_cfi;
extern void l0_reset(void), l1_reset(void);
extern struct cfi_pair unscaled;
static int matched[2], conflict[2];
static int pair_bins[4][4], errors_cfi, grant_bins[4], checks[12];
static int status_counts[5], changed[9], comparisons, different_length, different_bits;
static int same_message, same_block, tail_diff, align_nonzero, transport_nonzero;
static int first_len, first_bits, prefix_mismatch, extension_count, extra_bytes;
static uint8_t first_data[128];
static struct sib_stream first_stream;

/* Compare a bit span without including the following alignment bits. */
static bool equal_span(const uint8_t *a,int i,const uint8_t *b,int j,int size)
{
    for (int k=0;k<size;k++)
        if ((((a[(i+k)/8] >> (7-(i+k)%8)) ^ (b[(j+k)/8] >> (7-(j+k)%8))) & 1)) return false;
    return true;
}

/* Consume the signed values, flags and counts locally. Never log the fields. */
struct decoded_summary { int events, lists, options; };
static void consume_sib(void *ctx,unsigned id,int64_t value)
{
    struct decoded_summary *v=ctx;
    v->events++;
    if (rules[id].kind==3) v->lists+=(int)value;
    if (rules[id].kind==1 && value) v->options++;
}

static void inspect_si(const uint8_t *p,int len)
{
    struct sib_stream s;
    struct decoded_summary flags={0};
    int rc=sib_read(&s,p,len*8,consume_sib,&flags);
    status_counts[rc]++;
    if (!rc) {
        int next=(s.pos+7)&~7;
        extension_count += s.end[8]>0;
        align_nonzero += padding_or(p,s.pos,next);
        extra_bytes += next<len*8;
        transport_nonzero += padding_or(p,next,len*8);
        if (!first_len) {
            memcpy(first_data,p,len);
            first_stream=s;
            first_stream.ctx=NULL;
            first_stream.data=first_data;
            first_len=len;
            first_bits=s.pos;
        } else {
            comparisons++;
            bool same=s.pos==first_bits && equal_span(p,0,first_data,0,s.pos);
            bool block=len==first_len && !memcmp(p,first_data,len);
            different_length+=len!=first_len;
            different_bits+=s.pos!=first_bits;
            same_message+=same;
            same_block+=block;
            tail_diff+=same && !block;
            for (int i=0;i<9;i++) {
                int n=s.end[i]-s.begin[i];
                changed[i]+=n!=first_stream.end[i]-first_stream.begin[i] ||
                    !equal_span(p,s.begin[i],first_data,first_stream.begin[i],n);
            }
        }
    }
    discard(&flags,sizeof(flags));
    discard(&s,sizeof(s));
}

static int verdict(const struct cfi_pair *p)
{
    return !p->control && p->value>=1 && p->value<=3 ? p->value : 0;
}

/* Both votes share pilots and symbols. The separate SI call uses neither vote. */
static void inspect_capture(struct stats *s,const uint32_t *words,int cp,float cfo)
{
    uint8_t payload[128]={0};
    struct sib1_info info={0};
    struct cfi_pair vote={0};
    esp_sdr_dl_set_cfo(cfo);
    window_slot=s->si_pairs;
    int rc=esp_sdr_cfi4(words,burst_n,cp,&vote);
    window_slot=0;
    if (rc) errors_cfi++;
    else pair_bins[verdict(&vote)][verdict(&unscaled)]++;
    esp_sdr_dl_set_cfo(cfo);
    s->si_attempts++;
    int len=esp_sdr_si_from_capture(words,burst_n,cp,5,payload,sizeof(payload));
    int g=si_used_cfi>=1 && si_used_cfi<=3 ? si_used_cfi : 0;
    grant_bins[g]++;
    if (g && !rc) {
        int decision[2]={verdict(&vote),verdict(&unscaled)};
        for (int i=0;i<2;i++) if (decision[i]) {
            matched[i]++;
            conflict[i]+=decision[i]!=g;
        }
    }
    s->grants+=g!=0;
    if (len<0) s->si_errors++;
    if (len>0) {
        s->si_crc++;
        int prefix=sib1_cell(payload,len,&info)==0;
        s->sib1+=prefix;
        int before=status_counts[0];
        inspect_si(payload,len);
        prefix_mismatch+=prefix!=(status_counts[0]>before);
    }
    discard(&info,sizeof(info));
    discard(payload,sizeof(payload));
}

/* Check known-good, truncated, wrong-choice and misaligned messages before RX. */
static bool fixture_check(void)
{
    struct sib_stream s;
    for (size_t k=0;k<sizeof(vectors)/sizeof(vectors[0]);k++) {
        const struct sib_vector *v=&vectors[k];
        if (sib_read(&s,v->data,8*v->size,NULL,NULL) || s.pos!=(int)v->bits ||
            padding_or(v->data,s.pos,8*v->size)) return false;
        if (!sib_read(&s,v->data,v->bits-1,NULL,NULL)) return false;
        uint8_t buf[128];
        memcpy(buf,v->data,v->size);
        buf[0]^=0x40;
        if (!sib_read(&s,buf,8*v->size,NULL,NULL)) return false;
        checks[0]++;
    }
    const uint32_t *const cases[]={iq_cfi1,iq_cfi2,iq_cfi3,iq_reserved,iq_wrong_sf,iq_noise};
    const int offsets[]={0,6,-6,135,-135};
    uint32_t *test=(uint32_t *)(void *)g_x0;
    memset(test,0,4096*sizeof(*test));
    if (!test) return false;
    esp_sdr_dl_set_pci(97);
    esp_sdr_dl_set_ports(4);
    esp_sdr_dl_set_cfo(0);
    for (int k=0;k<6;k++) {
        memcpy(test+600,cases[k],(4096-600)*sizeof(*test));
        for (int j=0;j<5;j++) {
            struct cfi_pair a={0};
            if (esp_sdr_cfi4(test,4096,576+offsets[j],&a)) { discard(test,4096*sizeof(*test)); return false; }
            int values[2]={verdict(&a),verdict(&unscaled)};
            for (int b=0;b<2;b++) {
                int f=1+5*b;
                if (k>=3) checks[f+2]+=!!values[b];
                else if (values[b]==k+1) checks[f+(j>=3)]++;
                else if (values[b]) checks[f+3]++;
                else checks[f+4]++;
            }
        }
    }
    discard(test,4096*sizeof(*test));
    esp_sdr_dl_set_pci(0);
    esp_sdr_dl_set_ports(2);
    return checks[1]==9 && checks[6]==9 && !checks[3] && !checks[4] && !checks[8] && !checks[9];
}

static void full_report(void)
{
    printf("FULL errors=%d cmp=%d length=%d bits=%d same=%d block=%d tail=%d align=%d nonzero=%d extra=%d ext=%d mismatch=%d bad0=%d bad1=%d",
           errors_cfi,comparisons,different_length,different_bits,same_message,same_block,tail_diff,
           align_nonzero,transport_nonzero,extra_bytes,extension_count,prefix_mismatch,l0_bad,l1_bad);
    for (int i=0;i<2;i++) printf(" matched%d=%d conflict%d=%d",i,matched[i],i,conflict[i]);
    discard(matched,sizeof(matched));
    discard(conflict,sizeof(conflict));
    for (int k=0;k<11;k++) printf(" t%d=%d",k,checks[k]);
    for (int k=0;k<5;k++) printf(" status%d=%d",k,status_counts[k]);
    for (int k=0;k<9;k++) printf(" d%d=%d",k,changed[k]);
    for (int i=0;i<4;i++) {
        printf(" g%d=%d",i,grant_bins[i]);
        for (int j=0;j<4;j++) printf(" p%d%d=%d",i,j,pair_bins[i][j]);
    }
    for (int a=0;a<2;a++)
        for (int i=0;i<3;i++)
            for (int j=0;j<9;j++)
                printf(" w%d%d%d=%d",a,i,j,a?l1_counts[i][j]:l0_counts[i][j]);
    putchar('\n');
    l0_reset(); l1_reset();
    discard(&first_stream,sizeof(first_stream));
    discard(first_data,sizeof(first_data));
    discard(changed,sizeof(changed));
    discard(status_counts,sizeof(status_counts));
    discard(grant_bins,sizeof(grant_bins));
    discard(pair_bins,sizeof(pair_bins));
    first_bits=first_len=comparisons=different_length=different_bits=same_message=same_block=0;
    errors_cfi=tail_diff=align_nonzero=transport_nonzero=extension_count=extra_bytes=prefix_mismatch=0;
}

