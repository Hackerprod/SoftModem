# SPDX-License-Identifier: AGPL-3.0-or-later
"""Separa las dos actualizaciones de pilotos en parejas de SI publica."""
from pathlib import Path
import sys

from make_gap import once
import late_phy
import make_late
import make_smooth


ASSIGNMENT = r"""/* Usar el indice programado para no desplazar las parejas tras un hueco.
 * El bit bajo selecciona los puertos 0 y 1. El siguiente selecciona 2 y 3. */
static uint16_t ports_assignment(int i)
{
    static const uint8_t order[] = {0, 1, 3, 2};
    const unsigned pair = (i - ANCHOR_CAL) / 2;
    const unsigned g = pair / 4, k = pair % 4;
    const unsigned mask = (order[k] + 2 * g + 2 * (phase_mode - 2) + join_inverse) & 3U;
    const unsigned parity = ((k >> 1) ^ (g >> 1) ^ join_inverse) & 1U;
    return mask | (parity << 2);
}

"""


SCHEDULE = r"""        /* La calibracion deja la fila en cero. SMT es comun al resto. */
        const bool post_cal = i >= ANCHOR_CAL;
        if (anchor_run) anchor_run->smooth[i].b = post_cal;
        struct late_row *late_slot = late_rows && post_cal ? &late_rows[i] : NULL;
        const uint16_t late_assignment = late_slot ? ports_assignment(i) : 0;
        if (late_slot) late_slot->flags = late_assignment;"""


REPORT = r"""        /* Incluir cada turno y distinguir la mascara asignada de la aplicada. */
        for (int i = 0; i < phase_count; i++) {
            const struct late_row *p = &late_rows[i];
            const unsigned flags = p->flags;
            printf("PORT i=%d mask=%u used=%u parity=%u done=%u err=%u d0=%d d1=%d "
                   "t01=%d t23a=%d t23b=%d n4=%d n8=%d n23=%d\n",
                   i, flags & 3U, (flags >> 4) & 3U, (flags >> 2) & 1U,
                   (flags >> 6) & 1U, (flags >> 3) & 1U,
                   p->d0, p->d1, p->t01, p->t23a, p->t23b, p->n4, p->n8, p->n23);
        }
        discard(late_rows, LATE_BYTES);
        late_rows = NULL;
"""


def ports(text):
    """Conserva el borrado de LATE y asigna antes de cualquier salto de captura."""
    staged = make_late.late(text)
    previous = once(make_smooth.CROSSOVER, 'static int smooth_arm(', 'static int late_arm(')
    staged = once(staged, previous, ASSIGNMENT)
    staged = once(staged, make_late.SCHEDULE, SCHEDULE)
    staged = once(staged, make_late.REPORT, REPORT)
    # Sin grant solo quedan la mascara y la paridad. Con grant el PHY debe
    # completar ambas medidas incluso si no aplica ninguna actualizacion.
    reset = """            if (late_slot && !row->grant)
                *late_slot = (struct late_row){.flags = late_assignment};"""
    return once(staged, reset, reset + """
            else if (late_slot) {
                const unsigned expected = late_assignment | ((late_assignment & 3U) << 4) | (1U << 6);
                if (late_slot->flags != expected) late_slot->flags |= 1U << 3;
            }""")


def downlink(src):
    """Aplica PORTS al PHY de LATE manteniendo la interfaz comun."""
    import ports_phy
    return ports_phy.transform(make_late.downlink(src))


def stage(generator, args):
    """Verifica las dos rutas de entrada y la interfaz antes de escribir los destinos."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = generator(src.read_text(encoding='utf8'))
    dl_text = downlink(dl.read_text(encoding='utf8'))
    if main_text.count(late_phy.DECL) != 1 or dl_text.count(late_phy.DECL) != 1:
        raise ValueError('Expected a single shared PORTS interface')
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(ports, sys.argv[1:])
