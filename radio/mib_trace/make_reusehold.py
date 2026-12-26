# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara REUSEHOLD con la seleccion continua de PROBEHOLD."""
import sys

from make_probehold import probehold
from make_reuse import instrument, stage


def reusehold(source):
    """Mantiene las ocho posiciones iniciales y las 96 de seguimiento continuo."""
    return instrument(probehold(source))


if __name__ == '__main__':
    stage(reusehold, sys.argv[1:])
