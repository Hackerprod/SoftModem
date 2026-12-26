# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara la confirmacion continua de LATE con las puertas originales de REUSEHOLD."""
import sys

from make_late import instrument, stage
from make_reusehold import reusehold


def latehold(source):
    """Reserva ocho posiciones de calibracion y mantiene B en las 96 siguientes."""
    return instrument(reusehold(source), hold=True)


if __name__ == '__main__':
    stage(latehold, sys.argv[1:])
