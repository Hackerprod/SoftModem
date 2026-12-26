# SPDX-License-Identifier: AGPL-3.0-or-later
"""Delega las dos rondas de 104 posiciones y sus controles a SPANHOLD."""
import sys

from spanhold_host import (CALIBRATION, INVERSE, ORDER, SLOTS, SpanHoldRecords, configure,
                           main, report, validate)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
