# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara las tres rejillas en sombra con la decision original en SF6."""
import sys

from make_scratch import instrument, stage
from make_spancheck import spancheck


def scratchcheck(source):
    """Conserva las 96 posiciones y el control de SPANCHECK."""
    return instrument(spancheck(source), shadow=True)


if __name__ == '__main__':
    stage(scratchcheck, sys.argv[1:], shadow=True)
