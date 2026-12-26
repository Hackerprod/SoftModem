# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara POWERHOLD para confirmar la ponderacion continua de SI publica."""
import sys

from make_power import instrument, stage
from make_tracked import tracked


HOLD = r"""/* El seguimiento y la ponderacion se activan al terminar la calibracion. */
static int power_arm(int i)
{
    return i >= ANCHOR_CAL;
}

"""


def powerhold(source):
    """Conserva las ocho posiciones de calibracion y las 96 posteriores de TRACKED."""
    return instrument(tracked(source), HOLD)


if __name__ == '__main__':
    stage(powerhold, sys.argv[1:])
