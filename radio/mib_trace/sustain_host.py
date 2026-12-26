# SPDX-License-Identifier: AGPL-3.0-or-later
"""Collect or audit the four fixed resets in a dedicated CLI process."""
import sys

import fine_host
import pairsib_host


def assignment(window, inv):
    """Enable every scheduled pair even when observations are missing."""
    return 1


def main(args):
    """Apply the same fixed schedule during collection and offline validation."""
    fine_host.ORDER = '2323'
    fine_host.INVERSE = '0000'
    pairsib_host.assignment = assignment
    if len(args) == 1:
        return pairsib_host.report(args[0])
    if len(args) == 3:
        return pairsib_host.run(*args)
    sys.exit('sustain_host.py PORT IMAGE OUT.json | sustain_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
