# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba la reserva durante los cuatro reinicios continuos de SCRATCHHOLD."""
import sys

import follow_host
import spanhold_host
from scratch_host import ScratchRecords, audit, report_series
from spanhold_host import CALIBRATION, INVERSE, ORDER, SLOTS, configure


class ScratchHoldRecords(ScratchRecords):
    """Incluye la calibracion y las 96 posiciones continuas en cada ronda."""

    slots = SLOTS


def validate(row, index):
    """Comprueba el brazo continuo y la liberacion de los tres bloques."""
    return audit(row, index, spanhold_host)


def report(path):
    """Conserva los cuatro reinicios previstos incluidos los incompletos."""
    return report_series(path, spanhold_host, validate)


def main(args):
    """Usa el calendario de SPANHOLD al recoger y auditar el archivo."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, ScratchHoldRecords, validate, report)
    sys.exit('scratchhold_host.py PORT IMAGE OUT.json | scratchhold_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
