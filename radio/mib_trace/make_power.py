# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara POWER con seguimiento comun y ponderacion por parejas de SI publica."""
from pathlib import Path
import sys

from make_gap import once
from make_pairsib import paired_downlink
from make_tracked import tracked
import power_phy
import quality_phy


CROSSOVER = r"""/* La calibracion usa peso unitario. Cada pareja conserva su rama aun con huecos. */
static int power_arm(int i)
{
    if (i < ANCHOR_CAL) return 0;
    static const uint8_t abba[] = {0, 1, 1, 0};
    int pair = (i - ANCHOR_CAL) / 2;
    return abba[pair % 4] ^ join_inverse;
}

"""

REPORT = r"""        /* Informar tambien las posiciones sin captura antes de borrar el barrido. */
        for (int i = 0; i < phase_count; i++) {
            const struct power_row *p = &anchor_run->power[i];
            printf("PWR i=%d b=%d applied=%d err=%d zero=%d clip=%d bits=%d\n",
                   i, p->b, p->applied, p->err, p->zero, p->clip, p->bits);
        }
"""


def instrument(staged, schedule):
    """Mantiene ANCH independiente de PWR y comparte el espacio ya verificado de g_x1."""
    marker = 'static struct anchor_sweep {'
    staged = once(staged, marker, power_phy.DECL + '\n' + marker +
                  '\n    struct power_row power[PHASE_CAPACITY];')
    marker = 'static void read_cfi(struct stats *s, uint64_t frame, int sfn, int pci, double period)'
    staged = once(staged, marker, schedule + marker)
    marker = '        int applied_hz = anchor_schedule(i);'
    staged = once(staged, marker, marker +
                  '\n        if (anchor_run) anchor_run->power[i].b = power_arm(i);')
    marker = '        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz);'
    staged = once(staged, marker,
                  '        power_current = anchor_run ? &anchor_run->power[i] : NULL;\n' +
                  marker + '\n        power_current = NULL;')
    marker = '        discard(anchor_run, QUALITY_BYTES);\n        anchor_run = NULL;'
    return once(staged, marker, REPORT + marker)


def power(source):
    """Programa ocho posiciones de calibracion y cuarenta y cuatro parejas cruzadas."""
    staged = once(tracked(source), 'PHASE_CAPACITY = 104', 'PHASE_CAPACITY = 96')
    return instrument(staged, CROSSOVER)


def stage(generator, args):
    """Aplica POWER a la salida PHY de TRACKED antes de escribir ambos destinos."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = generator(src.read_text(encoding='utf8'))
    tracked_dl = quality_phy.transform(paired_downlink(dl.read_text(encoding='utf8')))
    dl_text = power_phy.transform(tracked_dl)
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(power, sys.argv[1:])
