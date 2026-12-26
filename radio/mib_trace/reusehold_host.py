# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita REUSE durante las cuatro sesiones continuas de PROBEHOLD."""
import sys

import follow_host
import probehold_host
import smooth_host
from reuse_host import ReuseRecords, audit_reuse

ORDER = probehold_host.ORDER
INVERSE = probehold_host.INVERSE
SLOTS = probehold_host.SLOTS
CALIBRATION = probehold_host.CALIBRATION


def configure():
    """Conserva las ocho posiciones iniciales y las 96 de seguimiento."""
    probehold_host.configure()


def validate(row, index):
    """Comprueba la seleccion continua y el uso del simbolo en ambas SF."""
    stats = probehold_host.validate(row, index)
    stats.update(audit_reuse(row))
    return stats


def report(path):
    """Mantiene visibles las sesiones ausentes o fallidas."""
    return smooth_host.report(path, probehold_host, validate)


def main(args):
    """Comparte el lector de REUSE y la persistencia original de HOLD."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, ReuseRecords, validate, report)
    sys.exit('reusehold_host.py PORT IMAGE OUT.json | reusehold_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
