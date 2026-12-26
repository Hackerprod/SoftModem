# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara una confirmacion independiente y continua de SPAN."""
import sys

import make_epochhold
from make_span import instrument, stage


def spanhold(source):
    """Conserva ocho posiciones de calibracion y 96 en B con su paridad de ocho."""
    return instrument(make_epochhold.epochhold(source))


if __name__ == '__main__':
    stage(spanhold, sys.argv[1:])
