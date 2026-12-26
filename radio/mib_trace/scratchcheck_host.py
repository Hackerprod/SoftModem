# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba la reserva y los bancos en sombra de SCRATCHCHECK."""
import sys

import follow_host
import spancheck_host
from scratch_host import ScratchRecords, audit, report_series
from spancheck_host import CALIBRATION, INVERSE, ORDER, SLOTS, configure


def validate(row, index):
    """Mantiene la comparacion en sombra durante los dos reinicios."""
    return audit(row, index, spancheck_host)


def report(path):
    """Incluye cada intento sin sustituir sesiones fallidas."""
    return report_series(path, spancheck_host, validate)


def main(args):
    """Comparte la recogida y la auditoria de las dos rondas por reinicio."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, ScratchRecords, validate, report)
    sys.exit('scratchcheck_host.py PORT IMAGE OUT.json | scratchcheck_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
