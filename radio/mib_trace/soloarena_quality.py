# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrasta las cuatro clases de SOLO con los registros y las exclusiones de SOLOARENA."""
from contextlib import contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

from margin_host import require
import solo_quality as base
from solo_quality import CLASSES, MODES, counts, domains
import soloarena_host as host
import soloarena_metrics as metrics
from truth_metrics import ERRORS


def audited(path):
    """Conserva las exclusiones del lector y mantiene el origen separado de la calidad."""
    data, invalid = metrics.read_series(path)
    metrics.describe(path, data, invalid)
    return data, invalid


@contextmanager
def adapted():
    """Solo cambian el origen de los datos y los nombres del ensayo durante el informe."""
    with patch.multiple(base, host=host, read_series=audited), \
            patch.object(base, 'print', metrics.heading, create=True):
        yield


def analyze(row):
    """Obtiene los mismos estratos, ventanas e intervalos de una fila ya admitida."""
    with adapted():
        return base.analyze(row)


def repetition(cells, complete):
    """Exige un perjuicio en las cuatro combinaciones de modo y bloque de esta serie."""
    with adapted():
        return base.repetition(cells, complete)


def report(paths):
    """No otorga credito de calidad al control tecnico ni a una sonda con errores."""
    with adapted():
        return base.report(paths)


def self_test():
    """Recorre los 729 patrones originales con transporte de version tres y las cuatro clases."""
    import solo_reader_test as previous
    import soloarena_reader_test as tests
    from contextlib import redirect_stdout
    from io import StringIO

    prior = tests.previous_control()
    read = metrics.read_json

    def documents(path):
        if path.name == host.base.CONTROL:
            return prior
        return read(path)

    with adapted(), patch.object(previous, 'synthetic', tests.synthetic), \
            patch.object(metrics, 'read_json', documents), patch.object(Path, 'exists', return_value=False):
        require(base.self_test(), 'fallo en las pruebas de calidad heredadas')

    files = tests.documents()
    for name in host.SERIES:
        for row in files[name]['sessions']:
            # El cambio de los seis indicadores se transporta en ambas copias Y1.
            tests.improve(row, 1)
            tests.alter(row, 1, state=9)
            tests.improve(row, 6)
            tests.alter(row, 6, state=0x31)
    with tests.in_memory(files):
        with redirect_stdout(StringIO()) as log:
            require(report(host.SERIES), 'serie completa rechazada')
        for text in ('D3 combinaciones con 01 4/4', 'Perjuicio principal D3 repetido',
                     'comparacion ambos D3T3 16 0 8 8 0 saldo 0/16',
                     'origen soloarena_a temporal', 'origen soloarena_b propio'):
            require(text in log.getvalue(), 'falta resultado de calidad ' + text)
        failed = files[host.SERIES[1]]['sessions'][0]
        tests.fault(failed, 1, 8, 1, 2)
        with redirect_stdout(StringIO()) as log:
            require(not report(host.SERIES) and 'N/D por evidencia incompleta' in log.getvalue()
                    and 'errores_0x8A 1' in log.getvalue()
                    and 'comparacion ambos total 126 ' in log.getvalue(),
                    'se incorporo un error del observador al contraste')
    print('SOLOARENA calidad PASS con D3 y D3T3 en ambas fases y bloques, y exclusion de errores.')
    return True


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) not in (1, 2):
        sys.exit('soloarena_quality.py --self-test | soloarenacheck.json | soloarena_a.json | soloarena_b.json'
                 ' | soloarena_a.json soloarena_b.json')
    try:
        ok = self_test() if args == ['--self-test'] else report(args)
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Serie SOLOARENA no verificable', exc if isinstance(exc, ValueError) else 'revisar registros locales')
        sys.exit(2)
