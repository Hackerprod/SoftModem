# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara SMOOTHHOLD para confirmar el suavizado continuo de SI publica."""
import sys

from make_smooth import instrument, stage
from make_tracked import tracked


HOLD = r"""/* La rama B comienza al terminar la calibracion y se mantiene en los huecos. */
static int smooth_arm(int i)
{
    return i >= ANCHOR_CAL;
}

"""


def smoothhold(source):
    """Conserva las ocho posiciones de calibracion y las 96 posteriores de TRACKED."""
    return instrument(tracked(source), HOLD)


if __name__ == '__main__':
    stage(smoothhold, sys.argv[1:])
