# SPDX-License-Identifier: AGPL-3.0-or-later
"""Vincula COAST al historial original y aplica las puertas tecnicas de PACED."""
from collections import Counter
from contextlib import contextmanager
import hashlib
from itertools import product
import json
import math
from pathlib import Path
from unittest.mock import patch

import angle_host
import angle_metrics as archive
import coast_wire as wire
import confirmhold_host as prior
import fine_host
import hold_host
from margin_host import require
from midpoint_scope import _LOCK
import paced_scope as previous
from paced_scope import (CALIBRATION, CPU_MHZ, FIRST_CP, ORDER, PAIRS, RAW_SAMPLES, SLOTS,
                         Window, advance, check_geometry, geometry, window)
import reusehold_host
from solo_host import check_primary
from truth_metrics import ERRORS, unique_fields
from twin_host import check_hyper, grid_period, validate_join
import twin_wire

CONTROL = 'coastcheck.json'
SERIES = ('coast_a.json', 'coast_b.json')
OUTPUTS = {CONTROL: '23', **dict.fromkeys(SERIES, ORDER)}
INVERSIONS = {CONTROL: '00', SERIES[0]: '0011', SERIES[1]: '1100'}
IMAGE = 'coast.bin'
FIELDS = (angle_host.FIELDS - {'angle'}) | {'coast'}
HISTORY = {archive.SHORT: 84, SLOTS: 34}
# Identidades de los cuatro archivos previos fijadas antes de la nueva serie.
PACED_BIN = '1ca4c386d05be07b0c8c1ec9d39fe505ef97c99a7d70b35995c8d8c51ed3104d'
PACED_JSON = {
    'pacedcheck.json': 'e166765902b18fa3ea97602745332224bd6fd75b9ffd81c54086773920ab21ed',
    'paced_a.json': 'a3b82b732108042644027922728e07c943de7daa2220bad1210b94158f8155b1',
    'paced_b.json': 'a1aa032efbfde849b49395b13ccb2e7d56b68b0e67a57ce4bfa5466c80ffaeeb',
}
_pins = None


@contextmanager
def scope():
    """Una lectura conjunta usa una unica huella por archivo incluso en llamadas anidadas."""
    global _pins
    with _LOCK:
        if _pins is not None:
            yield
            return
        _pins = {}
        try:
            yield
        finally:
            _pins = None


@contextmanager
def configure(name):
    """Instala solo los ajustes compartidos del lector de capturas y restaura al salir."""
    require(name in OUTPUTS and (ORDER, SLOTS, CALIBRATION, PAIRS, CPU_MHZ) == ('2323', 104, 8, 48, 240),
            'calendario COAST incorrecto')
    with scope(), prior.configure(), patch.object(fine_host, 'ORDER', OUTPUTS[name]), \
            patch.object(fine_host, 'INVERSE', INVERSIONS[name]), \
            patch.object(reusehold_host, 'INVERSE', INVERSIONS[name]), \
            patch.object(hold_host, 'validate_join', validate_join):
        yield


def _bytes(path):
    """Vincula la comprobacion y el analisis a los mismos bytes sin releer el documento."""
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if _pins is not None:
        require(_pins.setdefault(path.absolute(), digest) == digest, 'cambio de archivo ' + path.name)
    return raw, digest


def pin_image(path):
    """Exige una imagen nueva compartida por el control y los dos bloques."""
    raw, digest = _bytes(Path(path).with_name(IMAGE))
    require(raw and digest not in (PACED_BIN, previous.MIDPOINT_BIN), 'imagen COAST vacia o anterior')
    return digest


def check_image(path, digest):
    """La huella declarada debe corresponder al binario de la misma carpeta."""
    require(type(digest) is str and digest.lower() == pin_image(path), 'SHA256 de coast.bin incorrecto')


def _document(raw, order):
    """Permite intentos sin iniciar y rechaza campos duplicados o un orden distinto."""
    data = json.loads(raw.decode('utf8'), object_pairs_hook=unique_fields)
    require(isinstance(data, dict) and set(data) == {'order', 'sha256', 'sessions'}
            and data['order'] == order and isinstance(data['sessions'], list)
            and len(data['sessions']) <= len(order), 'esquema u orden incorrecto')
    return data


def _reserve_paced(seen, name, data):
    """El veto de A2 es permanente. Sus dos rondas se reservan sin admitir ese reinicio."""
    order = previous.OUTPUTS[name]
    require(len(data['sessions']) == len(order) and data['sha256'].lower() == PACED_BIN,
            'historico o SHA256 de PACED incompleto')
    for i, row in enumerate(data['sessions']):
        if name == previous.SERIES[0] and i == 1:
            require(row['status'] == 'veto PROBE'
                    and all(type(row[k]) is int for k in ('index', 'mode', 'inv'))
                    and (row['index'], row['mode'], row['inv']) == (i+1, int(order[i]), int(previous.INVERSIONS[name][i]))
                    and len(row['probe']) == 4 and any(p['alt'] >= 250000 for p in row['probe']),
                    'veto historico PROBE PACED A2 ausente')
            twin_wire.admitted(row)
            check_geometry(row)
            grid_period(row['ph'])
        else:
            previous.validate(row, i, name)
        current = archive.sweeps(row, SLOTS, archived=True)
        require(all(len(group) == 1 for group in current.values()), 'historico PACED sin ambas rondas')
        require(not archive.reserve(seen, current), 'prefijo Y1 historico repetido en PACED')


@scope()
def history(path):
    """Anade los diez barridos previos a los 74 prefijos y 24 barridos reservados."""
    path = Path(path)
    seen = previous.history(path)
    require(_bytes(path.with_name(previous.IMAGE))[1] == PACED_BIN, 'SHA256 historico de paced.bin')
    for name, order in previous.OUTPUTS.items():
        raw, digest = _bytes(path.with_name(name))
        require(digest == PACED_JSON[name], 'SHA256 historico de ' + name)
        try:
            _reserve_paced(seen, name, _document(raw, order))
        except ValueError:
            raise
        except ERRORS as exc:
            raise ValueError('historico PACED no verificable') from exc
    require({k: len(v) for k, v in seen.items()} == HISTORY, 'reserva historica COAST incompleta')
    return seen


def check_coverage(row, values):
    """Exige doble asignacion en cada celda sin seleccionar por desenlace o cambio de inicio."""
    planned, observed = Counter(), Counter()
    for x in values:
        key = x.identity, x.b_first, x.a.phase, row['span'][x.i]['parity']
        planned[key] += 1
        if x.a.grant and x.b.grant:
            observed[key] += 1
    phase = 2*(row['mode']-2)
    cells = product((False, True), (False, True), (phase, phase+4), (0, 1))
    require(planned == {k: 2 if k[0] else 10 for k in cells}, 'desequilibrio del plan COAST')
    for key in planned:
        require(observed[key], f'falta doble asignacion identidad orden fase paridad {key}')
    return observed


def validate(row, index, name):
    """Conserva los vetos previos y verifica C1 sin exigir aciertos de las rutas."""
    try:
        require(name in OUTPUTS and type(index) is int and 0 <= index < len(OUTPUTS[name]),
                'indice COAST fuera del plan')
        require(isinstance(row, dict) and row.get('status') == 'complete', 'reinicio incompleto')
        require(FIELDS <= row.keys() <= FIELDS | {'lab', 'seconds'} and row['trace'] == []
                and type(row['plan']) is int, 'esquema de sesion incompatible con COAST')
        require(all(isinstance(row[k], dict) and all(type(v) is int for v in row[k].values())
                    for k in angle_host.SUMMARY), 'contadores COAST no enteros')
        if 'lab' in row:
            require(isinstance(row['lab'], dict) and set(row['lab']) == {f't{i}' for i in range(11)}
                    and all(type(v) is int for v in row['lab'].values()), 'esquema LAB incorrecto')
        if 'seconds' in row:
            require(type(row['seconds']) in (int, float) and math.isfinite(row['seconds'])
                    and row['seconds'] >= 0, 'duracion incorrecta')
        require(type(row['inv']) is int and row['inv'] == int(INVERSIONS[name][index]),
                'inversion COAST fuera del plan')
        with configure(name):
            counts = prior.validate(row, index)
        check_primary(row)
        grid_period(row['ph'])
        check_geometry(row)
        require(row['grid']['skips'] == 487 and row['dual']['total'] < 2**64
                and row['dual']['jobs'] == row['dual']['joins'] == 2*SLOTS,
                'duracion, saltos o trabajadores de A incorrectos')
        check_hyper(row)
        values = wire.unpack(row)
        coverage = check_coverage(row, values)
        ids = sum(n for k, n in coverage.items() if k[0])
        present = sum(coverage.values())
        counts.update(C1=wire.COPIES, completas=present, ausentes=len(values)-present,
                      identidades=ids, comparaciones=present-ids, celdas=len(coverage),
                      calidad=sum(x.same_geometry for x in values))
        return counts
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro COAST no verificable') from exc


def load(path):
    """Lee un documento y su imagen sin dar por admitidos los reinicios."""
    path = Path(path)
    require(path.name in OUTPUTS, 'archivo COAST desconocido')
    data = _document(_bytes(path)[0], OUTPUTS[path.name])
    check_image(path, data['sha256'])
    return data


@scope()
def inspect(path, seen):
    """Las posiciones vetadas y las no iniciadas conservan su indice original."""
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
    """Solo los dos controles completos permiten abrir los bloques principales."""
    path = Path(path).with_name(CONTROL)
    data, invalid = inspect(path, history(path) if seen is None else seen)
    require(not invalid, 'control tecnico COAST incompleto o fallido')
    return data


@scope()
def prerequisites(path):
    """Reserva el bloque A aun con vetos o sin aciertos antes de abrir B."""
    path = Path(path)
    require(path.name in OUTPUTS, 'archivo COAST desconocido')
    seen = history(path)
    if path.name in SERIES:
        check_control(path, seen)
        if path.name == SERIES[1]:
            for row in load(path.with_name(SERIES[0]))['sessions']:
                archive.reserve(seen, archive.sweeps(row))
    return seen


@scope()
def read_series(path):
    """Reproduce los antecedentes y devuelve los motivos de exclusion por indice base cero."""
    return inspect(path, prerequisites(path))


@scope()
def evaluate(path):
    """El control habilita ambos bloques sin sumar votos ni compensar sus ausencias."""
    path = Path(path)
    require(path.name == SERIES[1], 'la evaluacion conjunta requiere coast_b.json')
    seen = prerequisites(path.with_name(SERIES[0]))
    blocks = tuple(inspect(path.with_name(name), seen) for name in SERIES)
    return blocks, all(not invalid for _, invalid in blocks)
