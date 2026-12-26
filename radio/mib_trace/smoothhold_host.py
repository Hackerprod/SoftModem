# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge y comprueba la confirmacion continua de SMOOTH en SI publica."""
import sys

import follow_host
import hold_host
import power_host
import smooth_host

ORDER = hold_host.ORDER
INVERSE = hold_host.INVERSE
SLOTS = hold_host.SLOTS
CALIBRATION = hold_host.CALIBRATION


def configure():
    """Usa los cuatro reinicios y las 104 posiciones del plan HOLD."""
    hold_host.configure()


def validate(row, index):
    """Mantiene el seguimiento causal y exige B tras las ocho posiciones iniciales."""
    stats = power_host.audit_tracking(row, index, hold_host)
    stats.update(smooth_host.audit_smooth(row, continuous=True))
    return stats


def report(path):
    """Mantiene los denominadores originales incluso ante un reinicio fallido."""
    return smooth_host.report(path, hold_host, validate)


def main(args):
    """Reutiliza el lector de SMT con la asignacion continua del plan HOLD."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, smooth_host.SmoothRecords, validate, report)
    sys.exit('smoothhold_host.py PORT IMAGE OUT.json | smoothhold_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
