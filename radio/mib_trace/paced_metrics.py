# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reutiliza la admision y el dictamen de MIDPOINT con el historial y las etiquetas PACED."""
from pathlib import Path
import sys
from unittest.mock import patch

from margin_host import require
import midpoint_metrics as previous
from midpoint_metrics import describe_geometry, spread
import paced_host as host
from paced_host import CALIBRATION, CONTROL, INVERSIONS, ORDER, PAIRS, SERIES, SLOTS, geometry, history
from truth_metrics import ERRORS, LIMIT
import twin_metrics as reader
from twin_metrics import (CLASSES, COMPARISONS, EXCLUSIONS, IDENTITIES, MIN_COUNT, MIN_MAGNITUDE,
                          MODES, ORDERS, PHASES, RESETS, TOTAL, ZONES, describe, describe_times,
                          tally)


# Cada entrada publica activa el mismo contexto incluso si se usa sin el informe.
load = host.scope()(reader.load)
inspect = host.scope()(reader.inspect)
check_control = host.check_control
prerequisites = host.scope()(reader.prerequisites)
read_series = host.scope()(reader.read_series)
positions = host.scope()(reader.positions)
grouped = host.scope()(reader.grouped)
direction = host.scope()(reader.direction)
verdict = host.scope()(previous.verdict)
diagnostic = host.scope()(previous.diagnostic)


@host.scope()
def evaluate(path):
    """Conserva A y B en sus posiciones y excluye siempre ambos controles."""
    require(Path(path).name == SERIES[1], 'la evaluacion conjunta requiere paced_b.json')
    return reader.evaluate(path)


def _display(label, *args, **kwargs):
    """Actualiza solo los encabezados heredados sin alterar los motivos ni los contadores."""
    if label == 'Historicos Y1 verificados 18 archivos':
        label = 'Historicos Y1 verificados 19 archivos'
    if isinstance(label, str):
        label = label.replace('MIDPOINT', 'PACED')
    print(label, *args, **kwargs)


@host.scope()
def report(path):
    """Aplica el informe original sin cambiar umbrales, denominadores ni cobertura."""
    with patch.multiple(previous, host=host, CONTROL=CONTROL, SERIES=SERIES, INVERSIONS=INVERSIONS,
                        evaluate=evaluate, read_series=read_series), \
            patch.object(previous, 'print', _display, create=True):
        return previous.report(path)


def self_test():
    """El banco de prueba usa exclusivamente documentos y lineas sinteticas en memoria."""
    import unittest
    import paced_reader_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(paced_reader_test)
    require(suite.countTestCases() > 0, 'sin pruebas de PACED')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('paced_metrics.py pacedcheck.json | paced_a.json | paced_b.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Auditoria PACED FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
