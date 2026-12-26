/* Host-only bridge for synthetic pycrate values. No serial or radio access. */
#include "sib_uper.h"
__declspec(dllexport) int verify_synthetic(const uint8_t *in,int n,sib_sink sink)
{
    struct sib_stream stream;
    int status=sib_read(&stream,in,n*8,sink,NULL);
    return status ? -status : stream.pos;
}
