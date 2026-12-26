/* Exercise all bit truncations in the synthetic corpus on the host. */
#include <stdio.h>
#include "sib_uper.h"
#include "sib_vectors.h"
int main(void) {
    struct sib_stream s;
    int failures=0, cuts=0, fills=0;
    for (unsigned i=0;i<sizeof(vectors)/sizeof(*vectors);i++) {
        const struct sib_vector *v=vectors+i;
        int rc=sib_read(&s,v->data,8*v->size,NULL,NULL);
        if (rc || s.pos!=(int)v->bits || padding_or(v->data,s.pos,8*v->size)) {
            printf("bad %u rc %d pos %d expected %u\n",i,rc,s.pos,v->bits);
            failures++; continue;
        }
        for (unsigned j=0;j<v->bits;j++) {
            cuts++;
            if (!sib_read(&s,v->data,j,NULL,NULL)) failures++;
        }
        uint8_t data[128];
        memcpy(data,v->data,v->size);
        if (v->bits<8*v->size) {
            data[v->size-1]|=1;
            fills++;
            if (!padding_or(data,v->bits,8*v->size)) failures++;
        }
        data[0]^=64;
        if (!sib_read(&s,data,v->size*8,NULL,NULL)) failures++;
    }
    printf("vectors=%u cuts=%d fills=%d failures=%d\n",(unsigned)(sizeof(vectors)/sizeof(*vectors)),cuts,fills,failures);
    return failures!=0;
}
