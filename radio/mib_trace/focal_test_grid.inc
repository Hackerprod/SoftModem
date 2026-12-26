/* SPDX-License-Identifier: AGPL-3.0-or-later */
/* Banco exclusivo de PC. Los dobles entregan las 32 entradas blandas elegidas
 * despues de la ecualizacion, sin FFT, celdas, mensajes ni secuencias reales. */
typedef float cplxf;
typedef int srsran_sequence_state_t;
struct grid_ref { const float *input; };
static unsigned pair_index;
static float soft_pc[32];
static bool four_ports_pc;
enum { PCI = 0 };
#define FOUR_PORTS four_ports_pc

static struct grid_ref float_grid(const float *p, bool packed)
{
    assert(!packed);
    return (struct grid_ref){p};
}
static float grid_ref_at(struct grid_ref td, int index)
{
    assert(td.input == soft_pc && (unsigned)index < 600);
    return 0;
}
static void sfbc_pair_samples(float x, float y, const float *a, const float *b,
                              int k, int l, float *out, bool normalized)
{
    assert(!x && !y && !a && !b && k < l && normalized && pair_index < 8);
    memcpy(out, soft_pc + 4*pair_index++, 4*sizeof(float));
}
static void sfbc_fstd(float x, float y, const float *a, const float *b,
                      int k, int l, int port, float *out, bool normalized)
{
    assert(port == (pair_index & 1));
    sfbc_pair_samples(x, y, a, b, k, l, out, normalized);
}
static void srsran_sequence_state_init(int *state, uint32_t value)
{
    *state = (int)value;
}
static void srsran_sequence_state_gen_f(int *state, float scale, float *out, int n)
{
    assert(*state > 0 && scale == 1 && n == 32);
    for (int i = 0; i < n; i++) out[i] = 1;
}
#include "grid.inc"

/* El cuerpo original de la rama con CFI inicial cero se recibe sin editar. */
static int grant_pc;
static int pdcch_dl_grant(const uint32_t *words, int n, int start, int subframe, int *cfi,
                          uint16_t rnti, int *grant, int *control)
{
    assert(words && n > 0 && start >= 0 && grant && control);
    const float *fft = soft_pc, *h0 = NULL, *h1 = NULL;
    pair_index = 0;
#include "branch.inc"
    assert(pair_index == 8);
    return grant_pc;
}
static int primary_pc(int sf, int expected)
{
    int grant = 0, control = 0;
    const uint32_t in = 0, *words = &in;
    const int n = 1, start = 0;
    const uint16_t rnti = 0xffff;
#include "primary.inc"
    assert(cfi == expected);
    return ret;
}

/* Escoger magnitudes enteras que permitan validar los bytes tambien en Python. */
static void inputs_grid(int i, int cfi, bool moved)
{
    memset(soft_pc, 0, sizeof soft_pc);
    soft_pc[cfi - 1] = (float)(32 + i % 8);
    soft_pc[cfi % 3] = (float)(i % 7 + 1 + (moved ? 9 : 0));
    soft_pc[(cfi+1) % 3] = (float)(i % 3);
    four_ports_pc = (i & 1) != 0;
}
