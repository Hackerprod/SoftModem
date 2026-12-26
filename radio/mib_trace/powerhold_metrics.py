# SPDX-License-Identifier: AGPL-3.0-or-later
"""Evaluate the separate continuous weighted run with original thresholds."""
import sys
import hold_metrics
import powerhold_host

if __name__=='__main__':
    sys.exit(0 if hold_metrics.report(sys.argv[1],image='powerhold.bin',host=powerhold_host) else 2)
