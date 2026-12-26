# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge y comprueba la serie continua de parejas B de TRACKED."""
import sys

import follow_host
import hold_host

ORDER = hold_host.ORDER
INVERSE = hold_host.INVERSE
SLOTS = hold_host.SLOTS
CALIBRATION = hold_host.CALIBRATION


def configure():
    """Conserva las cuatro sesiones y las 104 oportunidades de HOLD."""
    hold_host.configure()


def validate(row, index):
    """Tras la calibracion cada pareja B aporta dos posiciones al historial."""
    return follow_host.audit(row, index, hold_host)


def report(path):
    """Cuenta las actualizaciones observadas sin excluir fallos de arranque."""
    return follow_host.report(path, hold_host, validate)


def main(args):
    """Mantiene los dos modos de uso del recolector HOLD."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, hold_host.HoldRecords, validate, report)
    sys.exit('tracked_host.py PORT IMAGE OUT.json | tracked_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
