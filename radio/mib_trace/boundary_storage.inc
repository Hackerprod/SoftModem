/* SPDX-License-Identifier: AGPL-3.0-or-later */
#include <stddef.h>

/* La marca de inicio cabe en el relleno que sigue a valid_mask. */
_Static_assert(offsetof(struct anchor_sweep, boundary_begin) ==
               offsetof(struct anchor_sweep, valid_mask) + 1 &&
               offsetof(struct anchor_sweep, boundary_begin) % _Alignof(struct anchor_sweep) != 0,
               "BOUNDARY requiere relleno en ANCHOR");
_Static_assert(_Alignof(struct truth_run) == 4 && sizeof(struct truth_run) <= 296,
               "Reserva de TRUTH incompatible");

enum {
    BND_BASE = 1, BND_LATE = 2, BND_SPACE = 4, BND_ALIGN4 = 8, BND_ALIGN8 = 16,
    BND_REQUIRED = BND_BASE | BND_LATE | BND_SPACE | BND_ALIGN4
};

/* Comprobar la direccion efectiva antes de convertir. Ocho solo es un contraste. */
static struct truth_run *truth_checked(unsigned *observed)
{
    if (!g_x0) {
        if (observed) *observed = 0;
        return NULL;
    }
    unsigned flags = BND_BASE;
    unsigned char *base = (unsigned char *)g_x0 + TRUTH_OFFSET;
    if (late_rows && (unsigned char *)late_rows == (unsigned char *)g_x0 + LATE_OFFSET)
        flags |= BND_LATE;
    if (TRUTH_OFFSET + sizeof(struct truth_run) <= 2048 * sizeof *g_x0)
        flags |= BND_SPACE;
    if ((uintptr_t)base % 4U == 0) flags |= BND_ALIGN4;
    if ((uintptr_t)base % 8U == 0) flags |= BND_ALIGN8;
    if (observed) *observed = flags;
    if ((flags & BND_REQUIRED) != BND_REQUIRED) return NULL;
    return (struct truth_run *)(void *)base;
}

/* Conservar las comprobaciones en cada observacion y confirmacion. */
static struct truth_run *truth_storage(void)
{
    return truth_checked(NULL);
}

/* Cada intervalo ocupa una palabra. La vuelta de la parte baja aporta un acarreo. */
static inline void truth_add(struct truth_run *run, uint32_t delta)
{
    const uint32_t previous = run->cycles_lo;
    run->cycles_lo += delta;
    run->cycles_hi += run->cycles_lo < previous;
}

/* Reconstruir el total solo al imprimir el cierre. */
static inline uint64_t truth_total(const struct truth_run *run)
{
    return ((uint64_t)run->cycles_hi << 32) | run->cycles_lo;
}
