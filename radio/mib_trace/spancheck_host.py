# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba BANK en sombra en dos reinicios independientes de SPAN."""
import sys

import follow_host
import reusecheck_host
from span_host import SpanRecords, audit, report_series

ORDER = reusecheck_host.ORDER
INVERSE = reusecheck_host.INVERSE
SLOTS = reusecheck_host.SLOTS
CALIBRATION = reusecheck_host.CALIBRATION


def configure():
    """Conserva las 96 posiciones por reinicio y ambas inversiones a cero."""
    reusecheck_host.configure()


def validate(row, index):
    """Exige el plan corto de sombra con los controles activos de REUSE."""
    return audit(row, index, reusecheck_host, continuous=False, shadow=True)


def report(path):
    """Informa los dos intentos sin mezclarlos con el ensayo activo."""
    return report_series(path, reusecheck_host, validate)


def main(args):
    """Fija el mismo calendario para la recogida y para la auditoria."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, SpanRecords, validate, report)
    sys.exit('spancheck_host.py PORT IMAGE OUT.json | spancheck_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
