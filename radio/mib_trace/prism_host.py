# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge PRISM con el lector de FOCAL y el contrato nuevo de F1."""
from functools import partial
from pathlib import Path
import sys
from unittest.mock import patch

import focal_host
import follow_host
import prism_metrics
import prism_scope as gate
import prism_wire as wire
from margin_host import require
from truth_metrics import ERRORS


def report(path):
    """Imprime integridad, calidad F1 y C/D por reinicio sin cambiar las decisiones."""
    return 0 if prism_metrics.report(path) else 2


def main(args):
    """Valida historial, imagen y controles antes de abrir el puerto serial."""
    if len(args) == 1:
        return report(args[0])
    if len(args) != 3:
        print('prism_host.py PORT prism.bin {prismcheck.json,prism_a.json,prism_b.json}',
              file=sys.stderr)
        return 2
    image, path = map(Path, args[1:])
    gate.original(path.name)
    require(image.name == gate.IMAGE and image.resolve() == path.with_name(gate.IMAGE).resolve(),
            'se requiere prism.bin junto al archivo de salida')
    require(not path.exists(), 'no se puede sustituir un bloque PRISM')
    names = (gate.CONTROL, *gate.SERIES)
    require(not any(path.with_name(name).exists()
                    for name in names[names.index(path.name) + 1:]),
            'ya existe un bloque PRISM posterior')
    try:
        with gate.scope():
            gate.advance()
            gate.prerequisites(path)
            gate.pin_image(path)
            with gate.configure(path.name), patch.object(focal_host, 'wire', wire):
                return follow_host.run(*args, focal_host.FocalRecords,
                                       partial(gate.validate, name=path.name), report)
    except (OSError, RecursionError, *ERRORS) as exc:
        print(str(exc) if isinstance(exc, ValueError) else
              'No se pudo verificar PRISM antes o despues del registro.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
