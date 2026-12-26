# SPDX-License-Identifier: AGPL-3.0-or-later
"""Aplica los contrastes originales de FOCAL a los reinicios de BUOY sin abrir puertos."""
from pathlib import Path
import re
import sys
from unittest.mock import patch

import buoy_scope as gate
import focal_metrics as focal
from margin_host import require
from truth_metrics import ERRORS


def _display(label, *args, **kwargs):
    """Solo cambia la etiqueta de los encabezados de la cohorte que se esta auditando."""
    if isinstance(label, str):
        label = label.replace('FOCAL', 'BUOY')
    print(label, *args, **kwargs)


def _resources(name, i, row, reason):
    """Distingue la llegada al bucle, los paquetes recibidos y la memoria de la admision."""
    label = f'{Path(name).stem}/S{i+1}'
    if not isinstance(row, dict):
        print('Instrumento', label, 'sin registro')
        return
    status = row.get('status')
    if type(status) is str and re.fullmatch(r'ERR init=-?[0-9]{1,10}', status):
        print('Instrumento', label, 'fallo de arranque', status)
    counts = []
    for key in ('coast', 'focal', 'transport'):
        section = row.get(key)
        packets = section.get('packets') if isinstance(section, dict) else None
        counts.append(len(packets) if isinstance(packets, list) else 'N/D')
    print('Instrumento', label, 'plan iniciado', 'si' if row.get('plan') == 2 else 'sin constancia',
          'paquetes registrados C1 F1 Y1', *counts)
    try:
        values = gate.memory(row)
    except ValueError:
        require(reason is not None, 'memoria sin verificar en un reinicio admitido')
        print('Memoria', label, 'sin verificar')
    else:
        print('Memoria', label, 'bytes pila receptor trabajador heap inicial mayor bloque', *values,
              'fuera de admision' if reason is not None else 'admitida')


@gate.scope()
def report(path):
    """El contexto comun protege y restaura el informe anterior incluso ante excepciones."""
    source = focal.trial

    def trial(name, i, row, reason, coverage):
        """Los recursos no intervienen en las comparaciones de calidad ni de formato."""
        _resources(name, i, row, reason)
        return source(name, i, row, reason, coverage)

    # El mismo informe recibe los nombres y la admision de BUOY en lugar de releer FOCAL.
    with patch.multiple(focal, gate=gate, trial=trial), patch.object(focal, 'print', _display, create=True):
        return focal.report(path)


def self_test():
    """Los documentos de prueba viven en memoria y no requieren la imagen de la placa."""
    import unittest
    import buoy_metrics_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(buoy_metrics_test)
    require(suite.countTestCases() > 0, 'sin pruebas de metricas BUOY')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


def main(args):
    """Solo una auditoria integra devuelve cero, con independencia de la hipotesis fisica."""
    if len(args) != 1:
        print('buoy_metrics.py --self-test |', ' | '.join(gate.OUTPUTS), file=sys.stderr)
        return 2
    try:
        ok = self_test() if args[0] == '--self-test' else report(args[0])
        return 0 if ok else 2
    except (OSError, RecursionError, *ERRORS):
        print('Auditoria BUOY FAIL. Registro, imagen o antecedentes no verificables.')
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
