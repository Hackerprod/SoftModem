# SPDX-License-Identifier: AGPL-3.0-or-later
"""Aplica a SOLOARENA el calendario y todos los vetos del receptor SOLO."""
from collections import Counter
import hashlib
from pathlib import Path
import sys
from unittest.mock import patch

import follow_host
from margin_host import require
import solo_host as base
from solo_host import (CALIBRATION, CONTROL_SLOTS, IDENTITY, INVERSE, ORDER, PAIRS, SLOTS,
                       UPER, SoloRecords, configure, is_control)
import soloarena_wire as wire
from soloarena_wire import diagnostic, pairs
from truth_metrics import ERRORS

CONTROL = 'soloarenacheck.json'
SERIES = ('soloarena_a.json', 'soloarena_b.json')
OUTPUTS = {CONTROL: '23', **dict.fromkeys(SERIES, ORDER)}
IMAGE = 'soloarena.bin'


def check_image(path, digest):
    """Exige la misma imagen local en el control y en ambos bloques."""
    image = Path(path).with_name(IMAGE)
    require(type(digest) is str and digest.lower() == hashlib.sha256(image.read_bytes()).hexdigest(),
            'SHA256 de soloarena.bin incorrecto')


def origins(row, probes):
    """Separa las solicitudes emparejadas de los controles de identidad sin suma."""
    counts = Counter()
    for j, probe in enumerate(probes):
        if not probe.state:
            continue
        require(not probe.cause and probe.primary == probe.shadow in (wire.OWN, wire.ARENA),
                'origen SO1 sin verificar')
        label = wire.ORIGINS[probe.primary]
        counts[label] += 1
        if is_control(row, j):
            counts['controles_' + label] += 1
            counts['identicos_' + label] += int(bool(probe.state & IDENTITY))
        else:
            counts['sumas_' + label] += 1
    return counts


def validate(row, index):
    """Sustituye solo la lectura de parejas durante la auditoria de SOLO y restaura al salir."""
    probes = wire.admitted(row)

    def checked(candidate):
        require(candidate is row, 'cambio de reinicio durante la auditoria')
        return wire.measurements(probes)

    with patch.object(base, 'pairs', checked):
        counts = base.validate(row, index)
    memory = origins(row, probes)
    require(sum(memory[key] for key in wire.ORIGINS[1:]) == counts['sombras']
            and sum(memory['identicos_' + key] for key in wire.ORIGINS[1:]) == counts['controles'],
            'recuento de origen SO1 incompatible')
    counts.update(memory)
    return counts


def report(path):
    """La salida dos identifica el bloque que no satisface sus propios criterios."""
    from soloarena_metrics import report as verdict
    return 0 if verdict(path) else 2


def main(args):
    """Conserva la creacion exclusiva y no condiciona el segundo bloque al resultado del primero."""
    if len(args) == 1:
        return report(args[0])
    if len(args) != 3:
        sys.exit('soloarena_host.py PORT soloarena.bin {soloarenacheck.json,soloarena_a.json,soloarena_b.json}'
                 ' | soloarena_host.py OUT.json')
    image, path = map(Path, args[1:])
    order = OUTPUTS.get(path.name)
    require(order is not None, 'salida SOLOARENA incorrecta')
    require(image.name == IMAGE and image.resolve().parent == path.resolve().parent,
            'se requiere soloarena.bin en la carpeta de salida')
    require(not path.exists(), 'no se puede sustituir un bloque SOLOARENA')
    from soloarena_metrics import check_control, history
    if path.name in SERIES:
        check_control(path)
    else:
        history(path)
    with configure(order):
        return follow_host.run(*args, SoloRecords, validate, report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, *ERRORS) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else 'No se pudo verificar SOLOARENA')
