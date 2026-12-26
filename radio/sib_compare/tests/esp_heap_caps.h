/* Host allocator only. This header is outside the firmware source tree. */
#include <stdlib.h>
static int simulate_oom;
#define heap_caps_malloc(size,caps) (simulate_oom ? NULL : malloc(size))
#define heap_caps_free free
