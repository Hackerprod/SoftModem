# SPDX-License-Identifier: AGPL-3.0-or-later
"""Aplica los mismos dos sondeos a la confirmacion continua de SMOOTHHOLD."""
import sys

from make_probe import instrument
from make_smooth import stage
from make_smoothhold import smoothhold


def probehold(source):
    """Conserva las posiciones y la seleccion de rama originales de SMOOTHHOLD."""
    return instrument(smoothhold(source))


if __name__ == '__main__':
    stage(probehold, sys.argv[1:])
