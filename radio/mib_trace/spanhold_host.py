# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita los cuatro reinicios continuos de SPAN tras la calibracion."""
import sys

import follow_host
import reusehold_host
from span_host import SpanRecords, audit, report_series

ORDER = reusehold_host.ORDER
INVERSE = reusehold_host.INVERSE
SLOTS = reusehold_host.SLOTS
CALIBRATION = reusehold_host.CALIBRATION


class SpanHoldRecords(SpanRecords):
    """Amplia solo el plan continuo a 104 posiciones por ronda."""

    slots = SLOTS


def configure():
    """Usa la misma longitud en PH y en las dos rondas de Y1."""
    reusehold_host.configure()


def validate(row, index):
    """Obliga a usar B tras calibrar y conserva la paridad de s8."""
    return audit(row, index, reusehold_host, continuous=True)


def report(path):
    """Mantiene todas las sesiones en el denominador sin reintentos."""
    return report_series(path, reusehold_host, validate)


def main(args):
    """Reutiliza la persistencia de HOLD y los controles de SPAN."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, SpanHoldRecords, validate, report)
    sys.exit('spanhold_host.py PORT IMAGE OUT.json | spanhold_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
