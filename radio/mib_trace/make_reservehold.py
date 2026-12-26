# SPDX-License-Identifier: AGPL-3.0-or-later
"""Conserva el plan continuo de SPANHOLD con la misma reserva RX."""
import sys

from make_reserve import stage
from make_spanhold import spanhold as reservehold


if __name__ == '__main__':
    stage(reservehold, sys.argv[1:])
