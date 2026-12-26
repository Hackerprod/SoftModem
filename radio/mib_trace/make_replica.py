# SPDX-License-Identifier: AGPL-3.0-or-later
"""Agrega la concordancia entre repeticiones al barrido publico de PROBE."""
from pathlib import Path
import sys

from make_gap import once
from make_pairsib import paired_downlink
from make_probe import probe
import make_smooth
import quality_phy
import replica_phy
import smooth_phy


STORAGE = r"""
/* El extremo de g_x0 queda libre durante el barrido rapido de SI. */
static struct replica_row *replica_rows;
enum {
    REPLICA_BYTES = PHASE_CAPACITY * sizeof(struct replica_row),
    REPLICA_OFFSET = 2048 * sizeof *g_x0 - REPLICA_BYTES
};
_Static_assert(PHASE_CAPACITY == 96 && sizeof(struct replica_row) == 20,
               "Unexpected REP layout");
_Static_assert(JOIN_VALUES * sizeof *join_soft + REPLICA_BYTES <= 2048 * sizeof *g_x0,
               "JOIN and REP overlap");
_Static_assert(_Alignof(float) % _Alignof(struct replica_row) == 0 &&
               REPLICA_OFFSET % _Alignof(struct replica_row) == 0, "REP scratch alignment");
"""


REPORT = r"""        /* Solo agregados por posicion. Borrar tambien las filas sin asignacion. */
        for (int i = 0; i < phase_count; i++) {
            const struct replica_row *p = &replica_rows[i];
            printf("REP i=%d ra=%d rb=%d ea=%d eb=%d da=%d db=%d za=%d zb=%d n=%d err=%d\n",
                   i, p->ra, p->rb, p->ea, p->eb, p->da, p->db, p->za, p->zb, p->n, p->err);
        }
        discard(replica_rows, REPLICA_BYTES);
        replica_rows = NULL;
"""


def instrument(staged):
    """Presta una fila solo al inspeccionar SI y la conserva hasta informar tras SMT."""
    if ('struct replica_row' in staged or staged.count('probe_report(&run);') != 1
            or staged.count('g_x1 = g_x0 + 2048;') != 1):
        raise ValueError('Expected PROBE with separate acquisition buffers and no REP')
    marker = 'static int16_t *join_soft;'
    staged = once(staged, marker, marker + '\n' + replica_phy.DECL + STORAGE)
    marker = '        quality_rows = anchor_run->rows;'
    staged = once(staged, marker, marker + '''
        /* Inicializar en read_cfi despues de la adquisicion y antes del primer hueco. */
        replica_rows = (struct replica_row *)(void *)((unsigned char *)g_x0 + REPLICA_OFFSET);
        discard(replica_rows, REPLICA_BYTES);''')
    marker = '        inspect_capture(s,b.words,cp,fallback_cfo + applied_hz);'
    staged = once(staged, marker, '''        replica_current = replica_rows ? &replica_rows[i] : NULL;
        if (replica_current) replica_current->err = 5;
''' + marker + '\n        replica_current = NULL;')
    marker = '            row->grant = s->grants > grants_before;'
    staged = once(staged, marker, marker + '''
            if (replica_rows && !row->grant) replica_rows[i] = (struct replica_row){0};''')
    return once(staged, make_smooth.REPORT, make_smooth.REPORT + REPORT)


def replica(source):
    """Mantiene sin cambios los sondeos y el calendario cruzado de PROBE."""
    return instrument(probe(source))


def downlink(source):
    """Instrumenta la salida de SMOOTH con ambas ramas sobre la misma asignacion."""
    tracked = quality_phy.transform(paired_downlink(source))
    return replica_phy.transform(smooth_phy.transform(tracked))


def stage(args):
    """Comprueba ambas transformaciones antes de escribir los dos destinos."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = replica(src.read_text(encoding='utf8'))
    dl_text = downlink(dl.read_text(encoding='utf8'))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(sys.argv[1:])
