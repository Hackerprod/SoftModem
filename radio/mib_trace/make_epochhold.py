# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara la confirmacion continua de EPOCH sin cambiar las reservas de pilotos."""
import sys

from make_epoch import instrument, stage
from make_latehold import latehold


def epochhold(source):
    """Mantiene B tras las ocho posiciones de calibracion durante 96 posiciones."""
    return instrument(latehold(source), hold=True)


if __name__ == '__main__':
    stage(epochhold, sys.argv[1:])
