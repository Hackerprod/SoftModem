# SPDX-License-Identifier: AGPL-3.0-or-later
"""Use the HOLD criteria without a change of thresholds."""
import sys
import hold_metrics
import tracked_host

if __name__=='__main__':
    sys.exit(0 if hold_metrics.report(sys.argv[1],image='tracked.bin',host=tracked_host) else 2)
