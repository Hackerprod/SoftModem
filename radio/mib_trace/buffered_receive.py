# SPDX-License-Identifier: AGPL-3.0-or-later
"""Increase Windows RX queue recommendation without changing any record checks."""
import os
from pathlib import Path
import runpy
import sys
import serial

class BufferedUART(serial.Serial):
    def open(self):
        """Reserve room for a full short experiment in case the host is descheduled."""
        super().open()
        if os.name == 'nt':
            self.set_buffer_size(rx_size=131072, tx_size=4096)

if __name__=='__main__':
    script = Path(sys.argv[1]).resolve()
    if script.parent != Path(__file__).resolve().parent or not script.name.endswith('_host.py'):
        sys.exit('Expected a local experiment collector')
    serial.Serial = BufferedUART
    sys.argv.pop(0)
    runpy.run_path(str(script), run_name='__main__')
