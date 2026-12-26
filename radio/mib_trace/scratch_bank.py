# SPDX-License-Identifier: AGPL-3.0-or-later
"""Separa los tres simbolos de SPAN del espacio del decodificador de SI."""

from make_gap import once
import span_bank


DECL = r"""
struct scratch_pool_stats {
    unsigned calls, got, freed, bytes, err, ready;
    uint64_t setup, close;
};
extern struct scratch_pool_stats scratch_stats;
void scratch_open(void);
void scratch_close(void);
"""


STORAGE = r"""#include "esp_heap_caps.h"
/* Cada simbolo ocupa un bloque interno independiente durante el barrido. */
enum { SCRATCH_COUNT = 3, SCRATCH_ALIGN = 16 };
typedef int16_t scratch_grid[2 * NUSED];
_Static_assert(sizeof(scratch_grid) == 2400, "Tamano de rejilla inesperado");
struct scratch_pool_stats scratch_stats;
static int16_t *scratch_blocks[SCRATCH_COUNT];
static bool scratch_in_sweep;
struct span_loan {
    int16_t **tones;"""


LIFETIME = r"""/* Borrar antes de devolver cualquier bloque, incluso tras una reserva parcial. */
static void scratch_release(void)
{
    const uint32_t tick = span_stamp();
    for (unsigned i = 0; i < SCRATCH_COUNT; i++)
        if (scratch_blocks[i]) batch_erase(scratch_blocks[i], sizeof(scratch_grid));
    for (unsigned i = 0; i < SCRATCH_COUNT; i++) {
        if (!scratch_blocks[i]) continue;
        heap_caps_free(scratch_blocks[i]);
        scratch_blocks[i] = NULL;
        scratch_stats.freed++;
    }
    scratch_stats.close += (uint32_t)(span_stamp() - tick);
}

/* Sin reintentos. La diferencia de direcciones evita desbordar el extremo. */
void scratch_open(void)
{
    const uint32_t tick = span_stamp();
    struct scratch_pool_stats *p = &scratch_stats;
    p->calls++;
    p->bytes = sizeof(scratch_grid);
    if (scratch_in_sweep || p->calls != 1 || p->got || p->freed || p->ready || p->err)
        p->err = 4;
    scratch_in_sweep = true;
    for (unsigned i = 0; i < SCRATCH_COUNT && !p->err; i++) {
        int16_t *block = heap_caps_aligned_alloc(SCRATCH_ALIGN, sizeof(scratch_grid),
                                                  MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT);
        if (!block) {
            p->err = 1;
            break;
        }
        const uintptr_t a = (uintptr_t)block;
        if (a % SCRATCH_ALIGN) p->err = 2;
        for (unsigned j = 0; j < i; j++) {
            const uintptr_t b = (uintptr_t)scratch_blocks[j];
            if ((a > b ? a - b : b - a) < sizeof(scratch_grid)) p->err = 3;
            /* Una direccion repetida solo puede liberarse una vez. */
            if (a == b) block = NULL;
        }
        if (block) {
            scratch_blocks[i] = block;
            p->got++;
        }
    }
    if (!p->err && p->got != SCRATCH_COUNT) p->err = 4;
    p->ready = !p->err;
    p->setup += (uint32_t)(span_stamp() - tick);
    if (p->err) scratch_release();
}

/* ready describe la reserva inicial. No autoriza accesos despues del cierre. */
void scratch_close(void)
{
    if (!scratch_in_sweep || scratch_stats.calls != 1) scratch_stats.err = 4;
    scratch_in_sweep = false;
    if (scratch_stats.ready) scratch_release();
    if (scratch_stats.freed != scratch_stats.got) scratch_stats.err = 4;
}

"""


def transform(text, original):
    """Sustituye solo el almacenamiento y conserva las dos decisiones de SPAN."""
    # Recuperar la reserva local de SI literalmente de la entrada DUAL.
    first, last = '\tstatic void *decoder;', '\tcontrol.decoder = decoder;'
    if original.count(first) != 1 or original.count(last) != 1:
        raise ValueError('Se requiere el decodificador local original de DUAL')
    local = original[original.index(first):original.index(last) + len(last)]
    text = once(text, '''\tif (!span_rx_decoder)
\t\tspan_rx_decoder = aligned_alloc(16, (sizeof(*control.decoder) + 15U) & ~(size_t)15U);
\tcontrol.decoder = span_rx_decoder;''', local)
    text = once(text, span_bank.DECL, span_bank.DECL + DECL)
    text = once(text, '''/* Solo la reserva alineada del decodificador RX. La arena no se presta.
 * El siguiente inicio del turbo reinicializa su propio bloque. */
static void *span_rx_decoder;
typedef int16_t span_tones[3][2 * NUSED];
struct span_loan {
    span_tones *tones;''', STORAGE)
    text = once(text, '''_Static_assert(sizeof(span_tones) == 7200 && sizeof(srsran_tdec_t) >= sizeof(span_tones),
               "Insufficient SPAN storage");
''', '')
    marker = '/* Dos mitades en el orden de grid_at. La FFT aun esta en enteros. */'
    text = once(text, marker, LIFETIME + marker)
    text = once(text, 'int16_t *tones = (*loan->tones)[symbol];',
                'int16_t *tones = loan->tones[symbol];')
    text = once(text, '''    if (span_rx_decoder && (uintptr_t)span_rx_decoder % 16U == 0)
        loan.tones = span_rx_decoder;
    else
        loan.failed = true;''', '''    if (scratch_in_sweep && scratch_stats.ready && !scratch_stats.err &&
            scratch_stats.got == SCRATCH_COUNT && !scratch_stats.freed) {
        loan.tones = scratch_blocks;
    } else {
        if (!scratch_stats.err) scratch_stats.err = 4;
        loan.failed = true;
    }''')
    text = once(text, '        batch_erase(loan.tones, sizeof(*loan.tones));',
                '''        for (unsigned i = 0; i < SCRATCH_COUNT; i++)
            batch_erase(loan.tones[i], sizeof(scratch_grid));''')
    if 'span_rx_decoder' in text or 'span_tones' in text or text.count(local) != 1:
        raise ValueError('El decodificador debe conservar su reserva local')
    return text
