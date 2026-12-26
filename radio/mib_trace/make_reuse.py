# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara REUSE sobre PROBE y registra solo agregados del simbolo 1."""
from pathlib import Path
import sys

from make_gap import once
from make_pairsib import paired_downlink
from make_probe import probe
import quality_phy
import reuse_phy
import smooth_phy


REPORT = r"""    /* Incluir SF5 y su control SF6 aun cuando no se alcanzo SI. */
    for (unsigned i = 0; i < 2; i++) {
        const struct reuse_row *p = &reuse_rows[i];
        printf("RUSE sf=%u shadow=@SHADOW@ calls=%u active=%u fail=%u bins=%u diff=%u "
               "want2=%u want3=%u used2=%u used3=%u llr=%u bad=%u\n",
               5U + i, p->calls, p->active, p->fail, p->bins, p->diff,
               p->want2, p->want3, p->used2, p->used3, p->llr, p->bad);
    }
    discard(reuse_rows, sizeof(reuse_rows));
"""


def report(shadow):
    """Fija el modo en la imagen sin agregar opciones al comando del receptor."""
    return once(REPORT, '@SHADOW@', '1' if shadow else '0')


def instrument(staged, shadow=False):
    """Aisla los contadores de cada barrido sin depender del almacenamiento de SI."""
    if ('struct replica_row' in staged or 'struct reuse_row' in staged
            or staged.count('probe_report(&run);') != 1):
        raise ValueError('Expected PROBE without REP or RUSE')
    marker = 'extern struct smooth_row *smooth_current;'
    staged = once(staged, marker, marker + '\n' + reuse_phy.DECL)
    marker = 'static void receive(long khz, int first_arm)\n{'
    staged = once(staged, marker, marker + '''
    /* Excluir cualquier actividad previa de inicializacion o de autoprueba. */
    discard(reuse_rows, sizeof(reuse_rows));''')
    cleanup = '    phase_count = 0;\n'
    grid = '    printf("GRID links='
    return once(staged, cleanup + grid, cleanup + report(shadow) + grid)


def reuse(source):
    """Conserva la calibracion y las parejas cruzadas de PROBE."""
    return instrument(probe(source))


def downlink(source, shadow=False):
    """Aplica REUSE al PHY original de PROBE despues de SMOOTH."""
    tracked = quality_phy.transform(paired_downlink(source))
    return reuse_phy.transform(smooth_phy.transform(tracked), shadow=shadow)


def stage(generator, args, shadow=False):
    """Valida destinos y modo comun antes de escribir los dos archivos de la imagen."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = generator(src.read_text(encoding='utf8'))
    if main_text.count(report(shadow)) != 1:
        raise ValueError('RUSE report does not match PHY mode')
    dl_text = downlink(dl.read_text(encoding='utf8'), shadow=shadow)
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(reuse, sys.argv[1:])
