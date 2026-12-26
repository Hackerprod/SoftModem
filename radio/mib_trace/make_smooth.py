# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara SMOOTH con seguimiento comun y metricas emparejadas de SI publica."""
from pathlib import Path
import sys

from make_gap import once
from make_pairsib import paired_downlink
from make_tracked import tracked
import quality_phy
import smooth_phy


CROSSOVER = r"""/* La calibracion siempre usa A. Los huecos conservan el turno de su pareja. */
static int smooth_arm(int i)
{
    if (i < ANCHOR_CAL) return 0;
    static const uint8_t abba[] = {0, 1, 1, 0};
    int pair = (i - ANCHOR_CAL) / 2;
    return abba[pair % 4] ^ join_inverse;
}

"""

REPORT = r"""        /* Publicar solo agregados al terminar el barrido y antes de liberar g_x1. */
        for (int i = 0; i < phase_count; i++) {
            const struct smooth_row *p = &anchor_run->smooth[i];
            printf("SMT i=%d b=%d applied=%d err=%d n0=%d n1=%d d0=%d d1=%d "
                   "t01=%d interior=%d zero=%d\n",
                   i, p->b, p->applied, p->err, p->n0, p->n1, p->d0, p->d1,
                   p->t01, p->interior, p->zero);
        }
"""


def instrument(staged, schedule):
    """Incluye SMT en el borrado y la comprobacion de espacio de g_x1 de TRACKED."""
    marker = 'static struct anchor_sweep {'
    staged = once(staged, marker, smooth_phy.DECL + '\n' + marker +
                  '\n    struct smooth_row smooth[PHASE_CAPACITY];')
    marker = 'static void read_cfi(struct stats *s, uint64_t frame, int sfn, int pci, double period)'
    staged = once(staged, marker, schedule + marker)
    marker = '        int applied_hz = anchor_schedule(i);'
    staged = once(staged, marker, marker +
                  '\n        if (anchor_run) anchor_run->smooth[i].b = smooth_arm(i);')
    marker = '        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz);'
    staged = once(staged, marker,
                  '        smooth_current = anchor_run ? &anchor_run->smooth[i] : NULL;\n' +
                  marker + '\n        smooth_current = NULL;')
    marker = '            row->grant = s->grants > grants_before;'
    staged = once(staged, marker, marker + '''
            /* Sin asignacion publica solo queda la rama programada. */
            if (anchor_run && !row->grant)
                anchor_run->smooth[i] = (struct smooth_row){.b = smooth_arm(i)};''')
    marker = '        discard(anchor_run, QUALITY_BYTES);\n        anchor_run = NULL;'
    return once(staged, marker, REPORT + marker)


def smooth(source):
    """Reserva ocho posiciones de calibracion y 44 parejas en orden ABBA o BAAB."""
    staged = once(tracked(source), 'PHASE_CAPACITY = 104', 'PHASE_CAPACITY = 96')
    return instrument(staged, CROSSOVER)


def stage(generator, args):
    """Valida ambos destinos y aplica SMOOTH a la ruta PHY de TRACKED sin ponderacion."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = generator(src.read_text(encoding='utf8'))
    tracked_dl = quality_phy.transform(paired_downlink(dl.read_text(encoding='utf8')))
    dl_text = smooth_phy.transform(tracked_dl)
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(smooth, sys.argv[1:])
