# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reserva el historial de FOCAL y comprueba la memoria de cada reinicio BUOY."""
from pathlib import Path

import angle_metrics as archive
import coast_scope as coast
import focal_scope as focal
from focal_scope import (CALIBRATION, ORDER, PAIRS, SLOTS, advance, scope)
from margin_host import require
import tide_scope as tide
from truth_metrics import ERRORS

IMAGE = 'buoy.bin'
CONTROL = 'buoycheck.json'
SERIES = ('buoy_a.json', 'buoy_b.json')
_NAMES = dict(zip((CONTROL, *SERIES), (focal.CONTROL, *focal.SERIES), strict=True))
OUTPUTS = {name: focal.OUTPUTS[base] for name, base in _NAMES.items()}
INVERSIONS = {name: focal.INVERSIONS[base] for name, base in _NAMES.items()}
HISTORY = {archive.SHORT: 95, SLOTS: 45}
# Estas huellas se fijaron al cerrar los dos intentos sin senal de FOCAL.
FOCAL_BIN = 'b475a8dba814a14b58703bd4479f835aeb7f20ef096a869f41aeb28bb71049fd'
FOCAL_JSON = '9467862a4dc2d8204a84d8d25797226c61a74a710b20e217b4dc4dba2ab53b46'


def original(name):
    """Devuelve la clave de calendario TIDE que espera el informe comun de FOCAL."""
    require(name in _NAMES, 'archivo BUOY desconocido')
    base = _NAMES[name]
    require((OUTPUTS[name], INVERSIONS[name]) == (focal.OUTPUTS[base], focal.INVERSIONS[base]),
            'calendario BUOY incompatible con FOCAL')
    return focal.original(base)


def configure(name):
    """Usa el plan original y restaura los lectores tras cada bloque."""
    return tide.configure(original(name))


def pin_image(path):
    """Vincula los tres documentos a una imagen nueva y estable durante la lectura."""
    raw, digest = coast._bytes(Path(path).with_name(IMAGE))
    require(raw and digest not in (FOCAL_BIN, tide.COAST_BIN, coast.PACED_BIN, coast.previous.MIDPOINT_BIN),
            'imagen BUOY vacia o anterior')
    return digest


def check_image(path, digest):
    """No se admite una huella de otro archivo o de otra imagen de la serie."""
    require(type(digest) is str and digest.lower() == pin_image(path), 'SHA256 de buoy.bin incorrecto')


def _check_prior(data, invalid):
    """Mantiene ambos fallos de arranque sin imputarles medidas ni perdidas de recepcion."""
    require(len(data['sessions']) == 2 and invalid == {0: 'reinicio incompleto', 1: 'reinicio incompleto'},
            'se requieren los dos fallos de arranque de FOCAL')
    empty = dict(packets=[], count=None, err=None)
    for i, row in enumerate(data['sessions']):
        require(row['status'] == 'ERR init=-42' and row['check'] is True and 'plan' not in row
                and all(type(row[k]) is int for k in ('index', 'mode', 'inv'))
                and (row['index'], row['mode'], row['inv']) == (i+1, int(data['order'][i]), 0),
                'intento historico FOCAL incompatible')
        require(all(row[k] == [] for k in ('trace', 'ph', 'join', 'qual', 'anch', 'smt', 'span', 'probe', 'ruse'))
                and row['coast'] == row['focal'] == empty
                and row['transport'] == dict(**empty, damaged=0, missing=[[], []]),
                'medidas inesperadas en el arranque de FOCAL')


@scope()
def history(path):
    """La reserva incluye todos los vetos de TIDE y ningun barrido ficticio de FOCAL."""
    prior = Path(path).with_name(focal.CONTROL)
    seen = focal.history(prior)
    require(coast._bytes(prior.with_name(focal.IMAGE))[1] == FOCAL_BIN, 'SHA256 historico de focal.bin')
    require(coast._bytes(prior)[1] == FOCAL_JSON, 'SHA256 historico de focalcheck.json')
    try:
        _check_prior(*focal.inspect(prior, seen))
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('historico FOCAL no verificable') from exc
    require({k: len(v) for k, v in seen.items()} == HISTORY, 'reserva historica BUOY incompleta')
    return seen


def memory(row):
    """Las marcas en bytes son contadores sin signo. No se exige un margen historico."""
    try:
        mib = row['mib']
        values = mib['stack_min'], row['dual']['stack'], mib['heap_init'], mib['largest_init']
        require(all(type(v) is int and 0 < v < 2**32 for v in values[:2]), 'pila BUOY invalida')
        require(all(type(v) is int and 0 < v < 2**32 for v in values[2:])
                and values[3] <= values[2] and type(mib['alloc_error']) is int and not mib['alloc_error'],
                'heap BUOY invalido')
        return values
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('memoria BUOY no verificable') from exc


def validate(row, index, name):
    """FOCAL conserva los vetos de BANK y POOL y comprueba las tres parejas de rondas."""
    original(name)
    counts = focal.validate(row, index, _NAMES[name])
    memory(row)
    return counts


@scope()
def load(path):
    """Conserva la longitud y el orden asignados incluso si el archivo quedo truncado."""
    path = Path(path)
    original(path.name)
    data = coast._document(coast._bytes(path)[0], OUTPUTS[path.name])
    check_image(path, data['sha256'])
    return data


@scope()
def inspect(path, seen):
    """Reserva cada prefijo antes de admitirlo para que tambien cuenten los vetados."""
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
    """Solo dos controles integros de esta imagen permiten pasar a los bloques principales."""
    path = Path(path).with_name(CONTROL)
    data, invalid = inspect(path, history(path) if seen is None else seen)
    require(not invalid, 'control tecnico BUOY incompleto o fallido')
    return data


@scope()
def prerequisites(path):
    """B requiere que exista A y reserva sus barridos independientemente del resultado."""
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
    """Audita un bloque en su posicion respecto de los documentos anteriores."""
    return inspect(path, prerequisites(path))


@scope()
def evaluate(path):
    """Solo B puede solicitar el informe conjunto de los ocho intentos principales."""
    path = Path(path)
    require(path.name == SERIES[1], 'la evaluacion conjunta requiere buoy_b.json')
    seen = prerequisites(path.with_name(SERIES[0]))
    blocks = tuple(inspect(path.with_name(name), seen) for name in SERIES)
    return blocks, all(not invalid for _, invalid in blocks)
