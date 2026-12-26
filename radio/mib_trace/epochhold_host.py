# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba los cuatro reinicios de EPOCH con B continua tras calibrar."""
import sys

import follow_host
import reusehold_host
import smooth_host
from epoch_host import EpochRecords, audit

ORDER = reusehold_host.ORDER
INVERSE = reusehold_host.INVERSE
SLOTS = reusehold_host.SLOTS
CALIBRATION = reusehold_host.CALIBRATION


class EpochHoldRecords(EpochRecords):
    """Acepta las 104 posiciones del plan continuo sin ampliar el plan cruzado."""

    slots = SLOTS


def configure():
    """Fija la misma longitud para PH y las dos rondas de X1."""
    reusehold_host.configure()


def validate(row, index):
    """Fuerza B tras la calibracion y conserva las paridades de EPOCH."""
    return audit(row, index, reusehold_host, continuous=True)


def report(path):
    """Mantiene visibles todos los reinicios sin sustituir los fallidos."""
    return smooth_host.report(path, reusehold_host, validate)


def main(args):
    """Reutiliza la persistencia de HOLD con la capacidad y los controles de EPOCH."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, EpochHoldRecords, validate, report)
    sys.exit('epochhold_host.py PORT IMAGE OUT.json | epochhold_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
