# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita los bancos PROBE junto con el seguimiento continuo de SMOOTHHOLD."""
import sys

import follow_host
import probe_host
import smooth_host
import smoothhold_host

ORDER = smoothhold_host.ORDER
INVERSE = smoothhold_host.INVERSE
SLOTS = smoothhold_host.SLOTS
CALIBRATION = smoothhold_host.CALIBRATION


def configure():
    """Usa los cuatro reinicios y las 104 posiciones de HOLD."""
    smoothhold_host.configure()


def validate(row, index):
    """Aplica la misma prueba de sincronizacion sin cambiar la asignacion continua."""
    stats = smoothhold_host.validate(row, index)
    stats.update(probe_host.audit_probe(row))
    return stats


def report(path):
    """Mantiene el denominador de HOLD y el detalle de los intentos fallidos."""
    return smooth_host.report(path, smoothhold_host, validate)


def main(args):
    """Comparte el lector PROBE entre la recogida y la auditoria de un archivo."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, probe_host.ProbeRecords, validate, report)
    sys.exit('probehold_host.py PORT IMAGE OUT.json | probehold_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
