# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge POWERHOLD y audita la ponderacion continua despues de la calibracion."""
import sys

import follow_host
import hold_host
import power_host
import tracked_host

ORDER = hold_host.ORDER
INVERSE = hold_host.INVERSE
SLOTS = hold_host.SLOTS
CALIBRATION = hold_host.CALIBRATION


def configure():
    """Mantiene los cuatro reinicios originales de TRACKED y sus 104 posiciones."""
    tracked_host.configure()


def validate(row, index):
    """Verifica TRACKED y exige B en todas las parejas posteriores a la calibracion."""
    stats = tracked_host.validate(row, index)
    stats.update(power_host.audit_power(row, continuous=True))
    return stats


def report(path):
    """Resume los contadores con los denominadores de la serie continua."""
    return power_host.report(path, hold_host, validate)


def main(args):
    """Reutiliza el lector POWER con el calendario continuo de TRACKED."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, power_host.PowerRecords, validate, report)
    sys.exit('powerhold_host.py PORT IMAGE OUT.json | powerhold_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
