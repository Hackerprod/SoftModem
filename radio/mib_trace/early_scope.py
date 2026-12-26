# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fija el historial y los vetos EARLY antes de admitir cualquier serie."""
import hashlib
import json
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

import angle_metrics as archive
import buoy_scope as buoy
import coast_scope as coast
import coast_wire
import focal_scope as focal
import prism_scope as prism
import seven_scope
import seven_wire
import early_wire as wire
from margin_host import require
from truth_metrics import unique_fields

IMAGE = 'early.bin'
CONTROL = 'earlycheck.json'
SERIES = ('early_a.json', 'early_b.json')
OUTPUTS = {CONTROL: '23', SERIES[0]: '2323', SERIES[1]: '2323'}
INVERSIONS = {CONTROL: '00', SERIES[0]: '0011', SERIES[1]: '1100'}
HISTORY = {96: 111, 104: 61}
CALIBRATION, SLOTS, PAIRS = seven_scope.CALIBRATION, seven_scope.SLOTS, seven_scope.PAIRS
REJECTION = seven_scope.REJECTION
geometry, grid_period = seven_scope.geometry, seven_scope.grid_period
advance = seven_scope.advance


@contextmanager
def scope():
    """Comparte el bloqueo de auditoria sin abrir dispositivos."""
    with coast.scope():
        yield


def original(name):
    """Exige el nombre y calendario EARLY fijados para cada salida."""
    require(name in OUTPUTS, 'archivo EARLY desconocido')
    return OUTPUTS[name], INVERSIONS[name]


def configure(name):
    """Aplica el calendario de recepcion anterior bajo el nombre EARLY solicitado."""
    original(name)
    base_name = {CONTROL: seven_scope.CONTROL,
                 SERIES[0]: seven_scope.SERIES[0],
                 SERIES[1]: seven_scope.SERIES[1]}[name]
    return seven_scope.configure(base_name)


def pin_image(path):
    """Exige y fija la imagen EARLY antes de validar una captura."""
    target = Path(path).with_name(IMAGE)
    raw = target.read_bytes()
    require(raw, 'imagen EARLY vacia')
    baseline = seven_scope.pin_image(path)
    digest = hashlib.sha256(raw).hexdigest()
    require(digest not in (baseline, focal.COAST_BIN, prism.pin_image(path), buoy.FOCAL_BIN,
                           coast.PACED_BIN, coast.previous.MIDPOINT_BIN),
            'imagen EARLY coincide con una version anterior')
    return digest


def check_image(path, digest):
    """Comprueba huella declarada solo cuando el binario esta disponible."""
    actual = pin_image(path)
    require(type(digest) is str and digest.lower() == actual,
            'SHA256 de early.bin incorrecto')


def validate(row, index, name):
    """Aplica toda la puerta TIDE heredada y luego el contrato nuevo de C1/F1."""
    original(name)
    import buoy_scope as buoy
    import seven_wire
    from truth_metrics import ERRORS
    try:
        seven_name = {CONTROL: seven_scope.CONTROL,
                      SERIES[0]: seven_scope.SERIES[0],
                      SERIES[1]: seven_scope.SERIES[1]}[name]
        with patch.object(focal, 'wire', wire), patch.object(coast_wire, 'VERSIONS', wire.C1_VERSIONS), \
                patch.object(coast_wire, 'unpack', lambda value: seven_wire._unpack_c1(
                    value, wire._c1_packets(value))):
            counts = focal.validate(row, index, prism._NAMES[seven_scope._NAMES[seven_name]])
        diagnostics(row, required_zero=True)
        buoy.memory(row)
        require(counts.get('F1') == wire.COPIES, 'contador F1 EARLY incorrecto')
        return counts
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro EARLY no verificable') from exc


def diagnostics(row, *, required_zero=False):
    """Comprueba copias C1, clases de calibracion y estados sin abrir Y1."""
    saved = row.get('coast', {})
    texts = saved.get('packets')
    require(isinstance(texts, list) and len(texts) == 2 * coast_wire.PAIRS and
            saved.get('count') == coast_wire.PAIRS, 'diagnostico C1 EARLY incompleto')
    packets = []
    values = []
    for turn in range(2):
        current = []
        for index in range(coast_wire.PAIRS):
            body = wire._seal_body(texts[turn * coast_wire.PAIRS + index], 72, 'C1')
            version, packet_index, mode, inv, _link = coast_wire.HEADER.unpack_from(body)
            require((version, packet_index, mode, inv) ==
                    (wire.C1_VERSIONS[turn], index, row['mode'], row['inv']),
                    'version u orden C1 EARLY incorrectos')
            current.append(body)
        if turn:
            require(all(current[i][1:] == packets[i][1:] for i in range(coast_wire.PAIRS)),
                    'copias C1 EARLY distintas')
        else:
            packets = current
        for ph in range(8):
            raw = current[16 + ph]
            code, status = raw[64], current[2 * ph][67] & 15
            require(code in (*range(8), 9), 'clase diagnostica C1 EARLY invalida')
            values.append((code, status))
    if required_zero:
        require(all(code == 0 and status != 10 for code, status in values),
                'clase o estado C1 de fallo en reinicio valido')
    return tuple(values)


def _baseline(path):
    """Verifica el control SEVEN conservado y agrega solo las filas con Y1 util."""
    path = Path(path)
    data_path = path.with_name('sevencheck.json')
    raw = data_path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() ==
            '5c16e50cb2a755e13a62e2f9b9d452421ecaf1dcc2c203effd943a8a861114c3',
            'SHA256 de sevencheck.json historico incorrecto')
    seen = seven_scope.history(path)
    with patch.object(coast_wire, 'VERSIONS', (4, 132)):
        data, invalid = seven_scope.inspect(data_path, seen)
    require(len(data['sessions']) == 2 and set(invalid) == {0} and
            data['sessions'][0].get('status') == 'Malformed PROBE counters' and 1 not in invalid,
            'control SEVEN no conserva S1 vetada y S2 integra')
    require({key: len(value) for key, value in seen.items()} == HISTORY,
            'reserva historica EARLY no es 111/61')
    return seen


def history(path):
    """Conserva los antecedentes 110/60 y el unico reinicio SEVEN admisible."""
    return _baseline(path)


def load(path):
    """Lee esquema, orden e imagen sin escribir ni alterar el documento."""
    path = Path(path)
    require(path.name in OUTPUTS, 'archivo EARLY desconocido')
    data = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_fields)
    require(isinstance(data, dict) and set(data) == {'order', 'sha256', 'sessions'} and
            data['order'] == OUTPUTS[path.name] and isinstance(data['sessions'], list) and
            len(data['sessions']) <= len(data['order']), 'esquema u orden EARLY incorrecto')
    check_image(path, data['sha256'])
    return data


def inspect(path, seen):
    """Mantiene posiciones y reservas de intentos vetados sin excluirlos."""
    path = Path(path)
    data = load(path)
    invalid = {}
    for index, row in enumerate(data['sessions']):
        try:
            repeated = archive.reserve(seen, archive.sweeps(row))
            require(not repeated, 'barrido Y1 EARLY reutilizado')
            validate(row, index, path.name)
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            invalid[index] = str(exc)
    for index in range(len(data['sessions']), len(data['order'])):
        invalid[index] = 'sin iniciar'
    return data, invalid


def prerequisites(path):
    """Exige los dos controles tecnicos antes de abrir cualquier bloque de serie."""
    path = Path(path)
    original(path.name)
    seen = history(path)
    if path.name in SERIES:
        data, invalid = inspect(path.with_name(CONTROL), seen)
        require(len(data['sessions']) == 2 and not invalid,
                'control tecnico EARLY no valido 2/2')
        if path.name == SERIES[1]:
            prior, _ = inspect(path.with_name(SERIES[0]), seen)
            require(len(prior['sessions']) == 4, 'serie A EARLY incompleta antes de B')
    return seen


def read_series(path):
    """Valida un archivo conservando cada posicion programada y cada veto."""
    return inspect(path, prerequisites(path))


def evaluate(path):
    """Lee A y B con una reserva compartida y devuelve su estado conjunto."""
    path = Path(path)
    require(path.name == SERIES[1], 'la evaluacion EARLY conjunta requiere early_b.json')
    seen = prerequisites(path.with_name(SERIES[0]))
    blocks = tuple(inspect(path.with_name(name), seen) for name in SERIES)
    return blocks, all(not invalid for _, invalid in blocks)
