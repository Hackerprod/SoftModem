# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reuse the phase collector with a fixed eight boot timing experiment."""
import sys
import phase_host

ORDER = '23232323'
INVERSE = '00111100'


class InversePort:
    """Forward reset lines and reads unchanged and prefix only phase commands."""
    def __init__(self, port):
        self._port = port

    def __getattr__(self, name):
        return getattr(self._port, name)

    def __setattr__(self, name, value):
        if name in ('dtr', 'rts'):
            setattr(self._port, name, value)
        else:
            object.__setattr__(self, name, value)

    def write(self, data):
        if not data.startswith((b'phase2 ', b'phase3 ')):
            raise ValueError('Unexpected inverse command')
        return self._port.write(b'inv ' + data)


def run(port, image, out):
    """Assign inversion by planned boot index so failures never shift the sequence."""
    session = phase_host.session

    def collect(stream, row, cd):
        row['inv'] = int(INVERSE[row['index'] - 1])
        session(InversePort(stream) if row['inv'] else stream, row, cd)

    phase_host.session = collect
    try:
        return phase_host.run(port, image, out, ORDER)
    finally:
        phase_host.session = session


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('fine_host.py PORT IMAGE OUT.json')
    sys.exit(run(*sys.argv[1:]))
