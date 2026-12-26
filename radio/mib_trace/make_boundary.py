# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba la reserva de TRUTH sin cambiar el procesamiento ni los paquetes."""
from pathlib import Path
import sys

from make_gap import once
import make_scratch
import make_truth


BEGIN = """    unsigned begin;
    struct truth_run *run = truth_checked(&begin);
    if (anchor_run) anchor_run->boundary_begin = begin;"""

REPORT = r"""    unsigned finish = 0;
    struct truth_run *run = (anchor_run || late_rows) ? truth_checked(&finish) : NULL;
    unsigned self = truth_self();
    unsigned count = 0, err = 0;
    const unsigned begin = anchor_run ? anchor_run->boundary_begin : 0U;
    const unsigned ready = phase_count == PHASE_CAPACITY && phase_rows && anchor_run &&
                           quality_rows == anchor_run->rows && !join_soft;
    printf("BND begin=%u finish=%u ready=%u\n", begin, finish, ready);
    if (run && ready) {"""


def instrument(text):
    """Cambiar solo la reserva y el informe del observador de signos."""
    if 'boundary_begin' in text or 'BND begin=' in text:
        raise ValueError('BOUNDARY ya esta presente')
    # Guardar la marca fuera de la reserva que se comprueba, incluso si esta falla.
    text = once(text, '    uint8_t valid_mask;\n} *anchor_run;',
                '    uint8_t valid_mask, boundary_begin;\n} *anchor_run;')
    text = once(text, 'struct truth_run {\n    uint64_t cycles;',
                'struct truth_run {\n    uint32_t cycles_lo, cycles_hi;')
    storage = Path(__file__).with_name('boundary_storage.inc').read_text(encoding='ascii')
    text = once(text, """/* Comprobar tambien la direccion real antes de convertir el puntero. */
static struct truth_run *truth_storage(void)
{
    if (!g_x0 || !late_rows ||
        (unsigned char *)late_rows != (unsigned char *)g_x0 + LATE_OFFSET)
        return NULL;
    unsigned char *base = (unsigned char *)g_x0 + TRUTH_OFFSET;
    if ((uintptr_t)base % _Alignof(struct truth_run)) return NULL;
    return (struct truth_run *)(void *)base;
}
""", storage)
    start = 'static void truth_begin(void)\n{\n'
    text = once(text, start + '    struct truth_run *run = truth_storage();', start + BEGIN)
    text = once(text, '    run->cycles += cycles;', '    truth_add(run, cycles);')
    text = once(text, """    struct truth_run *run = truth_storage();
    unsigned self = truth_self();
    unsigned count = 0, err = 0;
    if (run && phase_count == PHASE_CAPACITY && phase_rows && anchor_run &&
        quality_rows == anchor_run->rows && !join_soft) {""", REPORT)
    return once(text, 'run ? run->cycles : UINT64_C(0)', 'run ? truth_total(run) : UINT64_C(0)')


def boundary(source):
    """Partir de TRUTH y conservar la ruta de enlace descendente de SCRATCH."""
    return instrument(make_truth.truth(source))


if __name__ == '__main__':
    make_scratch.stage(boundary, sys.argv[1:])
