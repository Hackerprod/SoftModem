# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prepara la comparacion del banco sin usarlo para la decision de SF6."""
import sys

import make_epoch
from make_span import instrument, stage


def spancheck(source):
    """Mantiene las 96 posiciones de EPOCH con el banco en sombra."""
    return instrument(make_epoch.epoch(source), shadow=True)


if __name__ == '__main__':
    stage(spancheck, sys.argv[1:], shadow=True)
