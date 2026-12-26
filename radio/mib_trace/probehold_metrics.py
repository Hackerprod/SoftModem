# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audit PROBE control and an independent continuous sequence after selection."""
import probehold_host
from probe_metrics import assess
from smoothhold_metrics import evaluate
import sys

if __name__=='__main__':
    clean = assess(sys.argv[1],probehold_host)
    stable = evaluate(sys.argv[1],host=probehold_host,image='probehold.bin')
    sys.exit(0 if clean and stable else 2)
