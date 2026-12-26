# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repite el plan de SPANCHECK con la reserva RX y la decision original."""
import sys

from make_reserve import stage
from make_spancheck import spancheck as reservecheck


if __name__ == '__main__':
    stage(reservecheck, sys.argv[1:], shadow=True)
