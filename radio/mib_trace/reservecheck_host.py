# SPDX-License-Identifier: AGPL-3.0-or-later
"""Usa sin cambios el calendario y los controles de sombra de SPANCHECK."""
import sys

from spancheck_host import (CALIBRATION, INVERSE, ORDER, SLOTS, SpanRecords, configure,
                            main, report, validate)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
