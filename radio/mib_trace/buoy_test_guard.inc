/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Solo PC. Hacer inaccesibles los candidatos completos si no hay prestamo
 * y el remanente durante el prestamo. Verificar que ASan respeta la marca. */
#ifdef __SANITIZE_ADDRESS__
#include <sanitizer/asan_interface.h>
enum { BUOY_ASAN_PC = 1 };
#else
enum { BUOY_ASAN_PC = 0 };
#endif

static void buoy_guard_pc(size_t first, bool block)
{
    assert(first == 0 || first == BUOY_BYTES);
#ifdef __SANITIZE_ADDRESS__
    unsigned char *p = (unsigned char *)&anchors;
    if (block) ASAN_POISON_MEMORY_REGION(p + first, sizeof anchors - first);
    else ASAN_UNPOISON_MEMORY_REGION(p + first, sizeof anchors - first);
    for (size_t i = 0; i < sizeof anchors; ++i)
        assert(!!__asan_address_is_poisoned(p + i) == (block && i >= first));
#else
    (void)block;
#endif
}
