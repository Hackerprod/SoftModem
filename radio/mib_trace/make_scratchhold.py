# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera la confirmacion continua con la misma reserva de SCRATCH."""
import sys

from make_scratch import instrument, stage
from make_spanhold import spanhold


def scratchhold(source):
    """Mantiene la calibracion seguida por 96 posiciones en B."""
    return instrument(spanhold(source))


if __name__ == '__main__':
    stage(scratchhold, sys.argv[1:])
