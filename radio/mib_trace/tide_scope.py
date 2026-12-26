# SPDX-License-Identifier: AGPL-3.0-or-later
"""Conserva el veto de COAST y separa los controles y las dos series de TIDE."""
import math
from pathlib import Path

import angle_metrics as archive
import coast_scope as coast
from coast_scope import (CALIBRATION, IMAGE, ORDER, PAIRS, SLOTS, advance, geometry,
                         grid_period, scope)
from coast_wire import COPIES
from margin_host import require
from probe_host import ROWS
from truth_metrics import ERRORS

CONTROL = 'tidecheck.json'
SERIES = ('tide_a.json', 'tide_b.json')
_NAMES = dict(zip((CONTROL, *SERIES), (coast.CONTROL, *coast.SERIES), strict=True))
OUTPUTS = {name: coast.OUTPUTS[base] for name, base in _NAMES.items()}
INVERSIONS = {name: coast.INVERSIONS[base] for name, base in _NAMES.items()}
HISTORY = {archive.SHORT: 85, SLOTS: 35}
# Las dos huellas identifican la imagen sin cambios y los dos intentos originales.
COAST_BIN = '9f019822c203888895d8042c0adb9abf4ab6064f39b391c8d1b3d76915e6fc8a'
COAST_JSON = 'deacd973de07a20b2439267aae75731fd17994a3e9c53e0a5ce1366901b533a2'
REJECTION = 'paquete incompatible con COAST'
KINDS = ('vacia', 'espacios', 'no_ascii', 'control', 'imprimible')
NUMBERS = ('start_ms', 'records_ms', 'probe', 'c1', 'y1')


def original(name):
    """Traduce solo el nombre del plan sin cambiar los archivos que se leen."""
    require(name in _NAMES, 'archivo TIDE desconocido')
    base = _NAMES[name]
    require((OUTPUTS[name], INVERSIONS[name]) == (coast.OUTPUTS[base], coast.INVERSIONS[base]),
            'calendario TIDE incompatible con COAST')
    return base


def configure(name):
    """Comparte el calendario y la restauracion del lector de COAST."""
    return coast.configure(original(name))


def pin_image(path):
    """El mismo ambito de lectura de COAST detecta cambios entre comprobaciones."""
    digest = coast.pin_image(path)
    require(digest == COAST_BIN, 'SHA256 de coast.bin incorrecto para TIDE')
    return digest


def check_image(path, digest):
    """Vincula cada documento nuevo a la imagen ya verificada."""
    require(type(digest) is str and digest.lower() == pin_image(path), 'SHA256 de coast.bin incorrecto')


def _check_prior(data, invalid):
    """Exige un primer control admitido y el segundo veto sin ningun paquete util."""
    require(len(data['sessions']) == 2 and invalid == {1: 'reinicio incompleto'},
            'se requieren los dos intentos originales de COAST con el segundo vetado')
    first, failed = data['sessions']
    require(first['status'] == 'complete' and failed['status'] == REJECTION
            and all(type(failed[k]) is int for k in ('index', 'mode', 'inv', 'plan'))
            and (failed['index'], failed['mode'], failed['inv'], failed['plan']) == (2, 3, 0, 2)
            and failed['check'] is True and failed['seconds'] == 3.10 and 'diagnostic' not in failed,
            'estado historico de COAST incorrecto')
    require(failed['probe'] == failed['ph'] == []
            and failed['coast'] == dict(packets=[], count=None, err=None)
            and failed['transport'] == dict(packets=[], count=None, err=None, damaged=0, missing=[[], []]),
            'paquetes inesperados en el veto historico de COAST')


@scope()
def history(path):
    """Reserva el barrido anterior completo sin admitir su control conjunto fallido."""
    prior = Path(path).with_name(coast.CONTROL)
    seen = coast.history(prior)
    require({k: len(v) for k, v in seen.items()} == {archive.SHORT: 84, SLOTS: 34},
            'reserva historica COAST incompleta')
    pin_image(prior)
    # inspect vuelve a leer el documento bajo las mismas huellas de scope.
    require(coast._bytes(prior)[1] == COAST_JSON, 'SHA256 historico de coastcheck.json incorrecto')
    try:
        _check_prior(*coast.inspect(prior, seen))
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('historico COAST no verificable') from exc
    require({k: len(v) for k, v in seen.items()} == HISTORY, 'reserva historica TIDE incompleta')
    return seen


def check_diagnostic(row):
    """Limita el diagnostico al rechazo literal y comprueba tiempos y conteos guardados."""
    require(isinstance(row, dict), 'reinicio incompleto')
    if row.get('status') != REJECTION:
        require('diagnostic' not in row, 'diagnostico TIDE fuera de un rechazo de COAST')
        return
    d = row.get('diagnostic')
    require(isinstance(d, dict) and set(d) == {'kind', *NUMBERS}
            and type(d['kind']) is str and d['kind'] in KINDS
            and all(type(d[k]) is int and d[k] >= 0 for k in NUMBERS)
            and d['records_ms'] <= d['start_ms'], 'esquema de diagnostico TIDE incorrecto')
    try:
        groups = row['probe'], row['coast']['packets'], row['transport']['packets']
        require(all(isinstance(group, list) and len(group) == d[key] <= limit
                    for key, group, limit in zip(('probe', 'c1', 'y1'), groups,
                                                 (ROWS, COPIES, 2*SLOTS), strict=True)),
                'conteos de diagnostico TIDE incorrectos')
        if 'seconds' in row:
            # El lector guarda la duracion total redondeada a centesimas de segundo.
            seconds = row['seconds']
            require(type(seconds) in (int, float) and math.isfinite(seconds) and seconds >= 0
                    and d['start_ms'] <= seconds * 1000 + 5, 'tiempo de diagnostico TIDE incorrecto')
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('diagnostico TIDE no verificable') from exc


def validate(row, index, name):
    """Mantiene intactos los vetos y requisitos de cobertura de ambas lecturas."""
    check_diagnostic(row)
    return coast.validate(row, index, original(name))


@scope()
def load(path):
    """Verifica esquema, orden y huella sin compactar los reinicios pendientes."""
    path = Path(path)
    original(path.name)
    data = coast._document(coast._bytes(path)[0], OUTPUTS[path.name])
    check_image(path, data['sha256'])
    return data


@scope()
def inspect(path, seen):
    """Reserva aun los prefijos de filas vetadas y conserva el indice de cada fallo."""
    path = Path(path)
    data = load(path)
    invalid = {}
    for i in range(len(data['order'])):
        if i >= len(data['sessions']):
            invalid[i] = 'sin iniciar'
            continue
        row = data['sessions'][i]
        repeated = archive.reserve(seen, archive.sweeps(row))
        try:
            require(not repeated, 'barrido Y1 ya utilizado')
            validate(row, i, path.name)
        except ValueError as exc:
            invalid[i] = str(exc)
    return data, invalid


@scope()
def check_control(path, seen=None):
    """Solo los dos controles nuevos completos habilitan el contraste."""
    path = Path(path).with_name(CONTROL)
    data, invalid = inspect(path, history(path) if seen is None else seen)
    require(not invalid, 'control tecnico TIDE incompleto o fallido')
    return data


@scope()
def prerequisites(path):
    """Comprueba antecedentes y reserva A aunque tenga vetos antes de abrir B."""
    path = Path(path)
    original(path.name)
    seen = history(path)
    if path.name in SERIES:
        check_control(path, seen)
        if path.name == SERIES[1]:
            for row in load(path.with_name(SERIES[0]))['sessions']:
                archive.reserve(seen, archive.sweeps(row))
    return seen


@scope()
def read_series(path):
    """Verifica un solo archivo frente a todos los barridos que lo preceden."""
    return inspect(path, prerequisites(path))


@scope()
def evaluate(path):
    """Exige los dos bloques completos sin usar los controles como observaciones."""
    path = Path(path)
    require(path.name == SERIES[1], 'la evaluacion conjunta requiere tide_b.json')
    seen = prerequisites(path.with_name(SERIES[0]))
    blocks = tuple(inspect(path.with_name(name), seen) for name in SERIES)
    return blocks, all(not invalid for _, invalid in blocks)
