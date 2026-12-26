# SPDX-License-Identifier: AGPL-3.0-or-later
"""Delega el calendario cruzado y toda la auditoria al lector de SPAN."""
import sys

from span_host import CALIBRATION, INVERSE, ORDER, SLOTS, SpanRecords, configure, main, report, validate


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
