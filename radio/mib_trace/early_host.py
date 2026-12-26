# SPDX-License-Identifier: AGPL-3.0-or-later
"""Punto de entrada EARLY para captura autorizada y auditoria offline."""
import sys
from functools import partial
from pathlib import Path
from unittest.mock import patch

import coast_wire
import early_metrics
import early_wire as wire
import focal_host
import follow_host
import early_scope as gate
from margin_host import require
from truth_metrics import ERRORS


def report(path):
    """Delega el informe sin abrir un puerto de captura."""
    return 0 if early_metrics.report(path) else 2


def main(args):
    """Valida las puertas antes de delegar una captura al recolector existente."""
    if len(args) == 1:
        return report(args[0])
    if len(args) != 3:
        print('early_host.py PORT early.bin {earlycheck.json,early_a.json,early_b.json}',
              file=sys.stderr)
        return 2
    image, path = map(Path, args[1:])
    gate.original(path.name)
    require(image.name == gate.IMAGE and image.resolve() == path.with_name(gate.IMAGE).resolve(),
            'se requiere early.bin junto al archivo de salida')
    require(not path.exists(), 'no se puede sustituir un bloque EARLY')
    names = (gate.CONTROL, *gate.SERIES)
    require(not any(path.with_name(name).exists()
                    for name in names[names.index(path.name) + 1:]),
            'ya existe un bloque EARLY posterior')
    try:
        with gate.scope():
            gate.advance()
            gate.prerequisites(path)
            gate.pin_image(path)
            with gate.configure(path.name), patch.object(focal_host, 'wire', wire), \
                    patch.object(coast_wire, 'VERSIONS', wire.C1_VERSIONS):
                return follow_host.run(args[0], str(image), str(path), focal_host.FocalRecords,
                                       partial(gate.validate, name=path.name), report)
    except (OSError, RecursionError, *ERRORS) as exc:
        print(str(exc) if isinstance(exc, ValueError) else
              'No se pudo verificar EARLY antes o despues del registro.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
