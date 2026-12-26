# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara FOLLOW con A fija y B estimada solo con posiciones anteriores."""
from pathlib import Path
import sys

from make_anchor import anchor
from make_gap import once
from make_pairsib import paired_downlink
from quality_phy import transform


UPDATE = r"""/* La ventana cuenta posiciones programadas. Un hueco ocupa su lugar. */
static int follow_hz(int i)
{
    int slots[ANCHOR_CAL], count = 0;
    for (int k = i - 1; k >= 0 && count < ANCHOR_CAL; --k) {
        if (k < ANCHOR_CAL || anchor_run->b[k])
            slots[count++] = k;
    }

    /* La primera pareja B parte del mismo valor que A incluso si A fue primero. */
    if (!count || slots[0] < ANCHOR_CAL) return anchor_run->delta;
    int prior = anchor_run->hz[slots[0]];
    const double pi = acos(-1.0);
    double x = 0.0, y = 0.0;
    for (int j = count - 1; j >= 0; --j) {
        int k = slots[j];
        const struct phase_row *ph = &phase_rows[k];
        const struct quality_row *q = &quality_rows[k];
        int phase = 2 * (phase_mode - 2) + 4 * (k & 1);
        if (!ph->grant || !join_rows[k].trust || q->invalid ||
            ph->phase != phase || ph->rv != join_rv(phase))
            continue;

        /* Deshacer la correccion aplicada antes de sumar en orden temporal. */
        double angle = (double)q->angle / 1000.0 + anchor_run->hz[k] * pi / 1000.0;
        x += cos(angle);
        y += sin(angle);
    }
    if (hypot(x, y) <= 1e-9) return prior;

    /* En empate se conserva la rama principal. Limitar antes del redondeo. */
    double hz = atan2(y, x) * 1000.0 / pi;
    if (hz - prior > 1000.0) hz -= 2000.0;
    else if (hz - prior < -1000.0) hz += 2000.0;
    if (hz > 1000.0) hz = 1000.0;
    else if (hz < -1000.0) hz = -1000.0;
    return (int)lround(hz);
}

/* Asignar antes de la captura y mantener el ajuste durante toda la pareja. */"""

APPLY = r"""    int hz = anchor_run->delta;
    if (anchor_run->b[i])
        hz = (i & 1) ? anchor_run->hz[i - 1] : follow_hz(i);
    anchor_run->hz[i] = hz;"""


def tracking(source):
    """Comparte la actualizacion entre ANCHOR y HOLD sin cambiar su calendario."""
    if '    anchor_run->b[i] = 1;' in source:
        comment = '/* Keep the frozen correction across missing observations. */'
        assignment = '    anchor_run->hz[i] = anchor_run->delta;'
    else:
        comment = '/* Schedule by pair ordinal even when a capture or timing check fails. */'
        assignment = '    anchor_run->hz[i] = anchor_run->b[i] ? anchor_run->delta : 0;'
    return once(once(source, comment, UPDATE), assignment, APPLY)


def follow(source):
    """Mantiene el cruce por parejas de ANCHOR con la misma calibracion inicial."""
    return tracking(anchor(source))


def stage(generator, args):
    """Valida los destinos y conserva exactamente la transformacion PHY de ANCHOR."""
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in args)
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = generator(src.read_text(encoding='utf8'))
    dl_text = transform(paired_downlink(dl.read_text(encoding='utf8')))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')


if __name__ == '__main__':
    stage(follow, sys.argv[1:])
