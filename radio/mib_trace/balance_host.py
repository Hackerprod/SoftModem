# SPDX-License-Identifier: AGPL-3.0-or-later
"""Repite SCRATCH y cuenta solo las dimensiones de los rechazos del lector."""
import hashlib
from pathlib import Path
import sys

import follow_host
from margin_host import require
from scratch_host import CALIBRATION, INVERSE, ORDER, SLOTS, ScratchRecords, configure, report, validate

IMAGE_SHA256 = 'b5f9894edac7b398454a369f87071f837552faab94e1b6aea75d66a858371083'


class CounterObserver:
    """Delega en el lector original y no guarda la linea ni el motivo textual."""

    def __init__(self, cb, row):
        self._cb = cb
        self._counts = row['observer'] = dict(format=0, schema=0, length=0, equals=0, non_ascii=0)

    def __getattr__(self, name):
        return getattr(self._cb, name)

    def decode_counters(self, line, tag, keys):
        """Cuenta los bytes ya entregados al parser solo si rechaza la linea."""
        try:
            return self._cb.decode_counters(line, tag, keys)
        except ValueError as exc:
            schema = exc.args == ('Unexpected ' + tag + ' counter schema',)
            self._counts['schema' if schema else 'format'] += 1
            self._counts['length'] += len(line)
            self._counts['equals'] += line.count(b'=')
            self._counts['non_ascii'] += sum(value >= 128 for value in line)
            raise


class ObservedSource:
    """Aisla el observador de cada reinicio sin modificar los modulos compartidos."""

    def __init__(self, cd, row):
        self._cd = cd
        self.cb = CounterObserver(cd.cb, row)

    def __getattr__(self, name):
        return getattr(self._cd, name)


class BalanceRecords(ScratchRecords):
    """Usa el mismo observador para los contadores de arranque y del barrido."""

    def __init__(self, cd, row):
        super().__init__(ObservedSource(cd, row), row)


def main(args):
    """Comprueba la imagen antes de crear el archivo o abrir el puerto."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        digest = hashlib.sha256(Path(args[1]).read_bytes()).hexdigest()
        require(digest == IMAGE_SHA256, 'SHA256 de SCRATCH incorrecto')
        return follow_host.run(*args, BalanceRecords, validate, report)
    sys.exit('balance_host.py PORT IMAGE OUT.json | balance_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
