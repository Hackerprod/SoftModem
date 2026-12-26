# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita la confirmacion independiente con LATE continuo tras la calibracion."""
import sys

import follow_host
import reusehold_host
import smooth_host
from late_host import LateRecords, audit

ORDER = reusehold_host.ORDER
INVERSE = reusehold_host.INVERSE
SLOTS = reusehold_host.SLOTS
CALIBRATION = reusehold_host.CALIBRATION


def configure():
    """Conserva los cuatro reinicios y las 104 posiciones de HOLD."""
    reusehold_host.configure()


def validate(row, index):
    """Exige B continua sin alterar la paridad de cada pareja programada."""
    return audit(row, index, reusehold_host, continuous=True)


def report(path):
    """Mantiene visibles los intentos fallidos y los reinicios ausentes."""
    return smooth_host.report(path, reusehold_host, validate)


def main(args):
    """Comparte el lector y la persistencia sin reintentos de LATE."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, LateRecords, validate, report)
    sys.exit('latehold_host.py PORT IMAGE OUT.json | latehold_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
