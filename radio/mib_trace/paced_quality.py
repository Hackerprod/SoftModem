# SPDX-License-Identifier: AGPL-3.0-or-later
"""Diagnostico PACED de pilotos y dispersion con la admision y los contrastes originales."""
from contextlib import contextmanager
import sys
from unittest.mock import patch

from margin_host import require
import midpoint_effect
import midpoint_quality as shared
import midpoint_temporal
import paced_scope as host
from truth_metrics import ERRORS


def _heading(title, *values, **options):
    """Solo cambia el titulo fijo. Las rutas y motivos del lector conservan su procedencia."""
    if title.startswith(('MIDPOINT ', 'Control tecnico MIDPOINT', 'Integridad para ',
                         'Evolucion MIDPOINT ', 'Beneficio exploratorio MIDPOINT.')):
        title = title.replace('MIDPOINT', 'PACED', 1)
    print(title, *values, **options)


def _require(condition, message):
    """Adapta solo las comprobaciones internas del informe sin interceptar errores del historial."""
    require(condition, message.replace('MIDPOINT', 'PACED', 1))


@contextmanager
def scope():
    """Restaura el lector y los rotulos incluso si la admision o una tabla falla."""
    with host.scope(), patch.multiple(shared, host=host, require=_require), \
            patch.object(shared, 'print', _heading, create=True), \
            patch.object(midpoint_temporal, 'print', _heading, create=True), \
            patch.object(midpoint_effect, 'print', _heading, create=True):
        yield


def report(paths):
    """La pausa es posterior a la medicion. Una admision comun alimenta todos los contrastes."""
    with scope():
        return shared.report(paths)


def self_test():
    """Prueba ambos controles y los dos bloques sobre documentos sinteticos en memoria."""
    import unittest
    import paced_quality_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(paced_quality_test)
    require(suite.countTestCases() > 0, 'sin pruebas de calidad PACED')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


def main(args):
    """El estado de salida refleja la integridad del conjunto y nunca la ventaja de un peso."""
    if len(args) not in (1, 2):
        print('paced_quality.py --self-test |', host.CONTROL, '|', *host.SERIES, file=sys.stderr)
        return 2
    try:
        ok = self_test() if args == ['--self-test'] else report(args)
        return 0 if ok else 2
    except (OSError, *ERRORS) as exc:
        print('Diagnostico PACED no verificable.',
              exc if isinstance(exc, ValueError) else 'Revisar los registros locales.')
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
