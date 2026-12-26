# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reserva las diez sesiones TIDE y mantiene separados los controles y bloques FOCAL."""
from pathlib import Path

import angle_metrics as archive
import coast_scope as coast
import coast_wire
import focal_wire as wire
from margin_host import require
import tide_scope as tide
from tide_scope import (CALIBRATION, COAST_BIN, COAST_JSON, COPIES, KINDS, NUMBERS, ORDER,
                        PAIRS, REJECTION, ROWS, SLOTS, advance, check_diagnostic, geometry,
                        grid_period, scope)
from truth_metrics import ERRORS

IMAGE = 'focal.bin'
CONTROL = 'focalcheck.json'
SERIES = ('focal_a.json', 'focal_b.json')
_NAMES = dict(zip((CONTROL, *SERIES), (tide.CONTROL, *tide.SERIES), strict=True))
OUTPUTS = {name: tide.OUTPUTS[base] for name, base in _NAMES.items()}
INVERSIONS = {name: tide.INVERSIONS[base] for name, base in _NAMES.items()}
HISTORY = {archive.SHORT: 95, SLOTS: 45}
# Huellas de los tres documentos cerrados antes del primer control FOCAL.
TIDE_JSON = {
    'tidecheck.json': '5334ef118fa4f4e61b63b1cd4e7234539cf164b8892aff8f6f33b80e58589fd9',
    'tide_a.json': '345ac24b079e4e67b7616c69fe860f8135dd08dc4109d0058e8a3327afd2be21',
    'tide_b.json': 'ea7fd432eb9ff60df395f7be6d158a456aaf269b5c906dde296a02ee0614aace',
}


def original(name):
    """Obtiene el calendario TIDE correspondiente sin cambiar los nombres de los registros."""
    require(name in _NAMES, 'archivo FOCAL desconocido')
    base = _NAMES[name]
    require((OUTPUTS[name], INVERSIONS[name]) == (tide.OUTPUTS[base], tide.INVERSIONS[base]),
            'calendario FOCAL incompatible con TIDE')
    return base


def configure(name):
    """Conserva el orden y las inversiones que usa el lector anterior."""
    return tide.configure(original(name))


def pin_image(path):
    """Exige una imagen nueva y fija su huella durante toda la lectura conjunta."""
    raw, digest = coast._bytes(Path(path).with_name(IMAGE))
    require(raw and digest not in (tide.COAST_BIN, coast.PACED_BIN, coast.previous.MIDPOINT_BIN),
            'imagen FOCAL vacia o anterior')
    return digest


def check_image(path, digest):
    """Cada archivo debe referirse a la misma imagen local."""
    require(type(digest) is str and digest.lower() == pin_image(path), 'SHA256 de focal.bin incorrecto')


def _check_veto(row):
    """Reproduce el rechazo de B1 sin concederle votos y comprueba su transporte completo."""
    require(row['status'] == 'veto PROBE' and len(row['probe']) == ROWS
            and [i for i, p in enumerate(row['probe']) if p['alt'] >= 250000] == [1],
            'veto historico PROBE TIDE B1 ausente')
    # La copia temporal permite llegar a la puerta PROBE del lector original.
    try:
        tide.validate(row | dict(status='complete'), 0, tide.SERIES[1])
    except ValueError as exc:
        require(exc.args == ('veto PROBE',), 'causa de veto TIDE B1 incorrecta')
    else:
        raise ValueError('TIDE B1 sin veto PROBE')
    coast_wire.unpack(row)
    coast.check_geometry(row)
    grid_period(row['ph'])


@scope()
def history(path):
    """Las dos rondas del veto de TIDE B1 tambien impiden reutilizar su prefijo."""
    path = Path(path)
    seen = tide.history(path)
    require({k: len(v) for k, v in seen.items()} == tide.HISTORY, 'reserva historica TIDE incompleta')
    for name in (tide.CONTROL, *tide.SERIES):
        prior = path.with_name(name)
        require(coast._bytes(prior)[1] == TIDE_JSON[name], 'SHA256 historico de ' + name)
        try:
            data, invalid = tide.inspect(prior, seen)
            expected = {0: 'reinicio incompleto'} if name == tide.SERIES[1] else {}
            require(len(data['sessions']) == len(tide.OUTPUTS[name]) and invalid == expected,
                    'historico TIDE incompleto o incompatible en ' + name)
            if expected:
                _check_veto(data['sessions'][0])
        except ValueError:
            raise
        except ERRORS as exc:
            raise ValueError('historico TIDE no verificable') from exc
    require({k: len(v) for k, v in seen.items()} == HISTORY, 'reserva historica FOCAL incompleta')
    return seen


def validate(row, index, name):
    """Aplica el esquema completo de TIDE antes de comprobar las decisiones de F1."""
    require(isinstance(row, dict), 'reinicio incompleto')
    prior = {key: value for key, value in row.items() if key != 'focal'}
    counts = tide.validate(prior, index, original(name))
    wire.unpack(row)
    counts.update(F1=wire.COPIES)
    return counts


@scope()
def load(path):
    """El esquema comun rechaza claves duplicadas y mantiene los intentos no iniciados."""
    path = Path(path)
    original(path.name)
    data = coast._document(coast._bytes(path)[0], OUTPUTS[path.name])
    check_image(path, data['sha256'])
    return data


@scope()
def inspect(path, seen):
    """Reserva tambien las filas vetadas y asigna cada motivo a su posicion original."""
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
    """Los dos controles FOCAL deben superar todas las puertas para abrir A o B."""
    path = Path(path).with_name(CONTROL)
    data, invalid = inspect(path, history(path) if seen is None else seen)
    require(not invalid, 'control tecnico FOCAL incompleto o fallido')
    return data


@scope()
def prerequisites(path):
    """B requiere la reserva de A incluso si A tiene vetos."""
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
    """Examina un solo bloque sin sustituir sus reinicios pendientes."""
    return inspect(path, prerequisites(path))


@scope()
def evaluate(path):
    """Conserva los ocho reinicios principales y deja los controles fuera del contraste."""
    path = Path(path)
    require(path.name == SERIES[1], 'la evaluacion conjunta requiere focal_b.json')
    seen = prerequisites(path.with_name(SERIES[0]))
    blocks = tuple(inspect(path.with_name(name), seen) for name in SERIES)
    return blocks, all(not invalid for _, invalid in blocks)
