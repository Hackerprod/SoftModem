# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara TRACKED con seguimiento en todas las parejas posteriores al arranque."""
import sys

from make_follow import stage, tracking
from make_hold import hold


def tracked(source):
    """Mantiene las ocho posiciones iniciales y las 96 posiciones B de HOLD."""
    return tracking(hold(source))


if __name__ == '__main__':
    stage(tracked, sys.argv[1:])
