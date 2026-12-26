# SPDX-License-Identifier: AGPL-3.0-or-later
"""Aplica las metas originales de SOLO y separa los origenes de los fallos del observador."""
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import sys
from unittest.mock import patch

from boundary_metrics import load as read_json
import confirm_host
import confirmhold_host
from margin_host import require
import solo_host
import solo_metrics as base
from solo_metrics import read_series as read_solo, scheduled, sweeps
import soloarena_host as host
from soloarena_host import CONTROL, PAIRS, SERIES, SLOTS
import soloarena_wire as wire
from truth_metrics import ERRORS

# Solo esquemas Y1 anteriores conocidos. Nunca leer B para evaluar A ni A para el control.
SHORT = confirm_host.SLOTS
ARCHIVE = {
    SHORT: ('spancheck.json', 'scratchcheck.json', 'scratch.json', 'balance.json',
            'boundarycheck.json', 'boundary.json', 'tonecheck.json', 'tone.json',
            confirm_host.CONTROL, confirm_host.SERIES),
    SLOTS: (confirmhold_host.SERIES, solo_host.CONTROL, *solo_host.SERIES),
}


def history(path):
    """Reconoce tambien barridos fallidos y prefijos de 96 sin mezclar sus resultados."""
    reserved = {size: set() for size in ARCHIVE}
    for size, names in ARCHIVE.items():
        with patch.object(base, 'SLOTS', size):
            for name in names:
                source = Path(path).with_name(name)
                if name != solo_host.CONTROL and not source.exists():
                    continue
                data = read_json(source)
                require(isinstance(data, dict) and isinstance(data.get('sessions'), list),
                        'archivo Y1 anterior no verificable')
                rows = [sweeps(row) for row in data['sessions']]
                if name == solo_host.CONTROL:
                    order = solo_host.OUTPUTS[name]
                    require(data.get('order') == order and len(rows) == len(order) and all(rows),
                            'faltan barridos del control SOLO anterior')
                for observed in rows:
                    reserved[size].update(observed)
    return reserved


@contextmanager
def adapted(path):
    """Reutiliza el lector y su control recursivo con reservas limitadas a este informe."""
    path = Path(path)
    require(path.name in host.OUTPUTS, 'archivo SOLOARENA desconocido')
    previous = history(path)

    def checked(source):
        data, invalid = read_solo(source)
        for i, row in enumerate(data['sessions']):
            if any(sweep[:size] in seen for sweep in sweeps(row) for size, seen in previous.items()):
                invalid[i] = 'barrido Y1 ya utilizado en ensayo anterior'
        return data, invalid

    with patch.multiple(base, host=host, CONTROL=CONTROL, SERIES=SERIES,
                        read_json=read_json, read_series=checked):
        yield


def check_control(path):
    """Ningun criterio de calidad o de origen decide la apertura de la serie."""
    with adapted(path):
        return base.check_control(path)


def read_series(path):
    """Conserva las posiciones originales de cada reinicio y todos los motivos de exclusion."""
    with adapted(path):
        return base.read_series(path)


def show_origins(name, counts):
    """Una activacion corresponde a una solicitud con los dos pases del mismo origen."""
    for key in wire.ORIGINS[1:]:
        controls = counts['controles_' + key]
        identities = counts['identicos_' + key]
        print('origen', name, key, 'activaciones', counts[key], 'sumas', counts['sumas_' + key],
              'controles_identicos', f'{identities}/{controls}' if controls else 'N/D')


def show_errors(name, row):
    """Expone solo contadores y causas de las filas vetadas sin atribuirles ciclos ni clases."""
    try:
        probes = host.diagnostic(row)
    except ERRORS:
        print('diagnostico', name, 'transporte no verificable')
        return
    failures = Counter((p.cause, p.primary, p.shadow) for p in probes if p.cause)
    print('diagnostico', name, 'fuera del contraste', 'SO1END_err', row['solo']['err'],
          'errores_0x8A', failures.total(), 'ausencias', sum(not p.state for p in probes),
          'otras_sondas_sin_acreditar', sum(bool(p.state) and not p.cause for p in probes))
    for (cause, primary, shadow), amount in sorted(failures.items()):
        print('error_sonda', name, 'causa', cause, wire.CAUSES[cause-1], 'primaria',
              wire.ORIGINS[primary], 'sombra', wire.ORIGINS[shadow], 'n', amount)


def describe(path, data, invalid):
    """Separa el uso temporal confirmado de los detalles de reinicios no admitidos."""
    total = Counter()
    for i, row in enumerate(data['sessions']):
        name = f'{Path(path).stem}/S{i+1}'
        if i in invalid:
            show_errors(name, row)
            continue
        counts = host.origins(row, wire.admitted(row))
        show_origins(name, counts)
        total.update(counts)
    show_origins(Path(path).stem, total)
    if not total['temporal']:
        print('Sin uso temporal acreditado en este bloque')


def heading(first, *items, **kwargs):
    """Identifica el ensayo en los titulos heredados sin alterar los resultados."""
    if isinstance(first, str):
        first = first.replace('SOLO', 'SOLOARENA')
    print(first, *items, **kwargs)


def report(path):
    """Calcula cobertura y tiempo con los mismos criterios sobre las mismas filas auditadas."""
    path = Path(path)
    data, invalid = read_series(path)
    describe(path, data, invalid)

    def verified(source):
        require(Path(source) == path, 'cambio de archivo durante el informe')
        return data, invalid

    with patch.multiple(base, host=host, CONTROL=CONTROL, SERIES=SERIES, read_series=verified), \
            patch.object(base, 'print', heading, create=True):
        return base.report(path)


def self_test():
    """Las pruebas usan paquetes construidos en memoria y no necesitan dispositivos."""
    import unittest
    import soloarena_reader_test
    suite = unittest.defaultTestLoader.loadTestsFromModule(soloarena_reader_test)
    require(suite.countTestCases() > 0, 'sin pruebas de SOLOARENA')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('soloarena_metrics.py soloarenacheck.json | soloarena_a.json | soloarena_b.json | --self-test')
    try:
        ok = self_test() if sys.argv[1] == '--self-test' else report(sys.argv[1])
        sys.exit(0 if ok else 2)
    except (OSError, *ERRORS) as exc:
        print('Auditoria SOLOARENA FAIL', exc if isinstance(exc, ValueError) else 'registro no verificable')
        sys.exit(2)
