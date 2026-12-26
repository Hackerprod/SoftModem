# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrasta REUSE con la segunda FFT original antes de activar el cambio."""
import sys

from make_probe import probe
from make_reuse import instrument, stage


def reusecheck(source):
    """Conserva el calendario de PROBE y declara la comparacion en ambas filas."""
    return instrument(probe(source), shadow=True)


if __name__ == '__main__':
    stage(reusecheck, sys.argv[1:], shadow=True)
