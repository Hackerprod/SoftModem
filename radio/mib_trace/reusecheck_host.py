# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comprueba las comparaciones en sombra de los dos primeros reinicios de PROBE."""
import sys

import fine_host
import follow_host
import probe_host
import reuse_host
import smooth_host
from margin_host import require

ORDER = probe_host.ORDER[:2]
INVERSE = probe_host.INVERSE[:2]
SLOTS = probe_host.SLOTS
CALIBRATION = probe_host.CALIBRATION


def configure():
    """Acorta solo la serie de reinicios sin cambiar el calendario de cada uno."""
    probe_host.configure()
    fine_host.ORDER = ORDER
    fine_host.INVERSE = INVERSE


def audit_reuse(row):
    """Exige la comparacion de todos los bins y LLR sin activar la ruta nueva."""
    return reuse_host.audit_reuse(row, shadow=True)


def validate(row, index):
    """Rechaza reinicios adicionales y conserva las comprobaciones de PROBE."""
    require(type(index) is int and 0 <= index < len(ORDER), 'wrong REUSECHECK reset')
    stats = probe_host.validate(row, index)
    stats.update(audit_reuse(row))
    return stats


def report(path):
    """Informa ambos intentos de sombra sin mezclarlos con la serie activa."""
    return smooth_host.report(path, sys.modules[__name__], validate)


def main(args):
    """Aplica el mismo plan a la recogida y a la auditoria de un archivo."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, reuse_host.ReuseRecords, validate, report)
    sys.exit('reusecheck_host.py PORT IMAGE OUT.json | reusecheck_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
