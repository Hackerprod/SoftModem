# SPDX-License-Identifier: AGPL-3.0-or-later
"""Extiende FOCAL con PRISM sin relajar sus vetos ni su historial previo."""
from pathlib import Path
from contextlib import contextmanager
from unittest.mock import patch

import angle_metrics as archive
import buoy_scope as buoy
import coast_scope as coast
import coast_wire
import focal_scope as focal
import prism_wire as wire
from margin_host import require
from truth_metrics import ERRORS

IMAGE = 'prism.bin'
CONTROL = 'prismcheck.json'
SERIES = ('prism_a.json', 'prism_b.json')
_NAMES = dict(zip((CONTROL, *SERIES), (focal.CONTROL, *focal.SERIES), strict=True))
OUTPUTS = {name: focal.OUTPUTS[base] for name, base in _NAMES.items()}
INVERSIONS = {name: focal.INVERSIONS[base] for name, base in _NAMES.items()}
HISTORY = {archive.SHORT: 103, focal.SLOTS: 53}
CALIBRATION, SLOTS, PAIRS = focal.CALIBRATION, focal.SLOTS, focal.PAIRS
REJECTION = focal.REJECTION
geometry, grid_period = focal.geometry, focal.grid_period
advance = focal.advance
BUOY_VETOES = ( {}, {1: 'reinicio incompleto'},
                {0: 'reinicio incompleto', 3: 'reinicio incompleto'} )

@contextmanager
def scope():
    """Comparte el bloqueo de COAST para fijar bytes durante toda la auditoria."""
    with coast.scope():
        yield


def configure(name):
    """Aplica el calendario historico del nombre PRISM y restaura ajustes al salir."""
    return focal.configure(_NAMES[name])


def original(name):
    """Obtiene el calendario FOCAL correspondiente al nombre de archivo PRISM."""
    require(name in _NAMES, 'archivo PRISM desconocido')
    base = _NAMES[name]
    require((OUTPUTS[name], INVERSIONS[name]) == (focal.OUTPUTS[base], focal.INVERSIONS[base]),
            'calendario PRISM incompatible con FOCAL')
    return focal.original(base)


def pin_image(path):
    """Exige un binario nuevo y fija su huella durante una lectura de lote."""
    raw, digest = coast._bytes(Path(path).with_name(IMAGE))
    buoy_digest = coast._bytes(Path(path).with_name(buoy.IMAGE))[1]
    require(raw and digest not in (focal.COAST_BIN, buoy.FOCAL_BIN, buoy_digest,
                                  coast.PACED_BIN, coast.previous.MIDPOINT_BIN),
            'imagen PRISM vacia o anterior')
    return digest


def check_image(path, digest):
    """Comprueba que el JSON declare los mismos bytes locales de la imagen."""
    require(type(digest) is str and digest.lower() == pin_image(path), 'SHA256 de prism.bin incorrecto')


def _history(path):
    """Revalida BUOY en su orden historico y reserva solo sus ocho barridos existentes."""
    path = Path(path)
    seen = buoy.history(path)
    for name, expected in zip((buoy.CONTROL, *buoy.SERIES), BUOY_VETOES, strict=True):
        _, invalid = buoy.inspect(path.with_name(name), seen)
        require(invalid == expected, f'vetos historicos BUOY cambiaron en {name}')
    require({key: len(values) for key, values in seen.items()} == HISTORY,
            'reserva historica PRISM no es 103/53')
    return seen


def history(path):
    """Conserva controles y vetos de BUOY antes de admitir cualquier captura PRISM."""
    return _history(path)


def validate(row, index, name):
    """Aplica los vetos previos de TIDE/FOCAL y luego el contrato PRISM de seis bytes."""
    original(name)
    try:
        with patch.object(focal, 'wire', wire):
            counts = focal.validate(row, index, _NAMES[name])
        diagnostics(row, required_zero=True)
        buoy.memory(row)
        require(counts.get('F1') == wire.COPIES, 'contador F1 PRISM incorrecto')
        return counts
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro PRISM no verificable') from exc


def diagnostics(row, *, required_zero=False):
    """Lee C1 sin depender de Y1 cuando un veto temprano impide cerrar el barrido."""
    require(isinstance(row, dict) and isinstance(row.get('coast'), dict), 'C1 ausente')
    packets = row['coast'].get('packets')
    require(isinstance(packets, list) and len(packets) == coast_wire.COPIES,
            'rondas C1 incompletas para diagnostico')
    saved = row['coast']
    require(type(saved.get('count')) is int and saved['count'] == coast_wire.PAIRS
            and type(saved.get('err')) is int and saved['err'] >= 0,
            'cierre C1 ausente para diagnostico')
    import base64
    values = []
    first = []
    for turn in range(2):
        for index in range(coast_wire.PAIRS):
            pos = turn * coast_wire.PAIRS + index
            raw = _decode_c1(packets[pos])
            head = coast_wire.HEADER.unpack_from(raw)
            require(head[:4] == (coast_wire.VERSIONS[turn], index, row['mode'], row['inv']),
                    f'cabecera o indice C1 incorrecto en ronda {turn} indice {index}')
            if turn == 0:
                first.append(raw)
            else:
                require(raw[1:-4] == first[index][1:-4],
                        f'copias C1 distintas en indice {index}')
        for ph in range(8):
            pos = turn * coast_wire.PAIRS + 16 + ph
            code = _decode_c1(packets[pos])[64]
            require(code in (*range(0, 8), 9),
                    f'clase de diagnostico C1 invalida en ronda {turn} PH{ph}')
            status = _decode_c1(packets[turn * coast_wire.PAIRS + 2 * ph])[67] & 0x0f
            values.append((turn, ph, code, status))
    if required_zero:
        require(all(code == 0 and status != 10 for _, _, code, status in values),
                'clase o estado C1 de fallo en reinicio valido')
    return tuple(values)


def check_failed_diagnostic(row, ph):
    """Comprueba clase PH, estado TWIN_FAULT y cierre sin exigir Y1 inexistente."""
    require(type(ph) is int and 0 <= ph < CALIBRATION, 'PH de diagnostico fuera de calibracion')
    values = diagnostics(row)
    samples = [(code, status) for _, index, code, status in values if index == ph]
    require(len(samples) == 2 and samples[0] == samples[1] and row['coast']['err'] > 0,
            'copias de clase o cierre fallido no concordantes')
    code, status = samples[0]
    require((1 <= code <= 7 or code == 9) and status == 10,
            'clase PRISM invalida o TWIN_FAULT 10 ausente')
    return samples[0][0]


def _decode_c1(text):
    """Decodifica solo tras exigir forma canonica y CRC individual del C1."""
    import base64
    import zlib
    require(type(text) is str and text.isascii() and len(text) == 96, 'texto C1 invalido')
    raw = base64.b64decode(text, validate=True)
    require(len(raw) == 72 and base64.b64encode(raw).decode('ascii') == text
            and zlib.crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little'),
            'C1 no canonico o CRC incorrecto')
    return raw


def load(path):
    """Lee orden, esquema y huella sin modificar el documento de salida."""
    import json
    from truth_metrics import unique_fields
    path = Path(path)
    require(path.name in OUTPUTS, 'archivo PRISM desconocido')
    raw, _ = coast._bytes(path)
    data = json.loads(raw.decode('utf8'), object_pairs_hook=unique_fields)
    require(isinstance(data, dict) and set(data) == {'order', 'sha256', 'sessions'}
            and data['order'] == OUTPUTS[path.name] and isinstance(data['sessions'], list)
            and len(data['sessions']) <= len(data['order']), 'esquema u orden PRISM incorrecto')
    check_image(path, data['sha256'])
    return data


def inspect(path, seen):
    """Reserva incluso las filas vetadas y conserva su indice original."""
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


def prerequisites(path):
    """Exige ambos controles y reserva A, aunque tenga vetos, antes de leer B."""
    path = Path(path)
    original(path.name)
    seen = history(path)
    if path.name in SERIES:
        check_control(path, seen)
        if path.name == SERIES[1]:
            prior, _ = inspect(path.with_name(SERIES[0]), seen)
            require(len(prior['sessions']) == len(OUTPUTS[SERIES[0]]),
                    'bloque A PRISM incompleto antes de B')
    return seen


def check_control(path, seen=None):
    """Exige dos controles tecnicos integros y con F1 cerrado sin errores."""
    path = Path(path).with_name(CONTROL)
    data, invalid = inspect(path, history(path) if seen is None else seen)
    require(not invalid and len(data['sessions']) == len(OUTPUTS[CONTROL]),
            'control tecnico PRISM incompleto o fallido')
    return data


def read_series(path):
    """Devuelve la admision sin sustituir reinicios ni compactar ausencias."""
    path = Path(path)
    return inspect(path, prerequisites(path))


def evaluate(path):
    """Evalua A y B en orden, preservando vetos de A al habilitar B."""
    path = Path(path)
    require(path.name == SERIES[1], 'la evaluacion conjunta requiere prism_b.json')
    seen = prerequisites(path.with_name(SERIES[0]))
    blocks = tuple(inspect(path.with_name(name), seen) for name in SERIES)
    return blocks, all(not invalid for _, invalid in blocks)
