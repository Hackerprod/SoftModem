# SPDX-License-Identifier: AGPL-3.0-or-later
"""Aisla PACED y conserva los vetos del lector MIDPOINT sin reconstruir copias perdidas."""
import base64
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
from unittest.mock import patch
import zlib

import angle_metrics as archive
from margin_host import require
import midpoint_scope as previous
from midpoint_scope import (CALIBRATION, CPU_MHZ, FIRST_CP, ORDER, PAIRS, RAW_SAMPLES, SLOTS,
                            Window, advance, check_geometry, geometry, window)
import span_wire
from truth_metrics import ERRORS, unique_fields
import twin_host
import twin_metrics
import twin_sessions
import twin_wire as wire

CONTROL = 'pacedcheck.json'
SERIES = ('paced_a.json', 'paced_b.json')
OUTPUTS = {CONTROL: '23', **dict.fromkeys(SERIES, ORDER)}
INVERSIONS = {CONTROL: '00', SERIES[0]: '0011', SERIES[1]: '1100'}
IMAGE = 'paced.bin'
HISTORY = {archive.SHORT: 74, SLOTS: 24}
# Las dos huellas fijan el antecedente, nunca una excepcion para un archivo PACED.
MIDPOINT_JSON = 'dda653df999b644fc022ed88af95a4e73d2979e8ed0433cad1516835e0592f94'
MIDPOINT_BIN = '944358abab8f9744c9850fdf59502e2d11cd39e41ca3bb3109ffc5c006a2c2b7'
_images = None


def _partial_links(row):
    """Audita el segundo archivo historico con cuatro enlaces de calibracion no verificables."""
    saved = row['twin']
    texts = saved['packets']
    require(set(saved) == {'count', 'err', 'packets'} and type(saved['count']) is int
            and saved['count'] == PAIRS and type(saved['err']) is int and not saved['err']
            and isinstance(texts, list) and len(texts) == wire.COPIES, 'cierre T1 historico incorrecto')
    # audit_transport ya comprobo el orden de ambas rondas y el patron exacto de huecos.
    missing = row['transport']['missing'][0]
    indices = (i for i in range(2*SLOTS) if i not in missing)
    available = dict(zip(indices, row['transport']['packets'], strict=True))
    unavailable = {2*i+h for i in missing for h in (0, 1)}
    first = []
    for pos, text in enumerate(texts):
        turn, j = divmod(pos, PAIRS)
        require(type(text) is str and text.isascii(), 'texto T1 historico invalido')
        raw = base64.b64decode(text, validate=True)
        require(len(raw) == wire.PACKET.size and base64.b64encode(raw).decode('ascii') == text
                and zlib.crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little'), 'CRC T1 historico')
        version, index, mode, inv, link = wire.HEADER.unpack_from(raw)
        require((version, index, mode, inv) == (wire.VERSIONS[turn], j, row['mode'], row['inv']),
                'orden T1 historico incorrecto')
        if turn:
            require(raw[1:-4] == first[j][1:-4], 'copias T1 historicas distintas')
        else:
            if j not in unavailable:
                require(link == wire.y1_crc(available, j), 'enlace T1 historico incorrecto')
            first.append(raw)
    return len(first) - len(unavailable)


def _reserve_midpoint(seen, data):
    """Exige el patron documentado y reserva ambos prefijos sin aportar decisiones al ensayo."""
    require(isinstance(data, dict) and set(data) == {'order', 'sha256', 'sessions'}
            and data['order'] == '23' and isinstance(data['sessions'], list)
            and len(data['sessions']) == 2, 'historico midpointcheck incompleto')
    require(type(data['sha256']) is str and data['sha256'].lower() == MIDPOINT_BIN,
            'SHA256 declarado de midpoint.bin incorrecto')
    for i, row in enumerate(data['sessions']):
        require(isinstance(row, dict) and all(type(row[k]) is int for k in ('index', 'mode', 'inv'))
                and (row['index'], row['mode'], row['inv']) == (i+1, i+2, 0)
                and row['status'] == ('complete', 'rondas Y1 incompletas')[i],
                'orden o estado historico de midpointcheck incorrecto')
        stats = span_wire.audit_transport(row, SLOTS)
        require(stats['y1_packets'] == (208, 206)[i] and stats['y1_damaged'] == i
                and row['transport']['missing'] == ([[], []], [[1, 2], []])[i],
                'patron de perdidas historicas Y1 de midpointcheck incorrecto')
        if i == 0:
            wire.packets(row)
        else:
            require(_partial_links(row) == 44, 'cobertura de enlaces historicos de midpointcheck')
        current = archive.sweeps(row, SLOTS, archived=True)
        require(all(len(group) == 1 for group in current.values()),
                'barrido Y1 historico de midpointcheck incompleto o contradictorio')
        require(not archive.reserve(seen, current), 'prefijo Y1 historico repetido en midpointcheck')


def history(path):
    """Analiza exactamente los bytes fijados por las huellas, sin una segunda lectura del JSON."""
    seen = previous.history(path)
    control = Path(path).with_name(previous.CONTROL)
    raw = control.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == MIDPOINT_JSON, 'SHA256 historico de midpointcheck.json')
    binary = control.with_name(previous.IMAGE).read_bytes()
    require(hashlib.sha256(binary).hexdigest() == MIDPOINT_BIN, 'SHA256 historico de midpoint.bin')
    try:
        _reserve_midpoint(seen, json.loads(raw.decode('utf8'), object_pairs_hook=unique_fields))
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('historico midpointcheck no verificable') from exc
    require({k: len(v) for k, v in seen.items()} == HISTORY, 'reserva historica PACED incompleta')
    return seen


def pin_image(path):
    """Comprueba que la misma imagen nueva acompana al control y a ambos bloques."""
    image = Path(path).with_name(IMAGE)
    binary = image.read_bytes()
    require(binary, 'imagen PACED vacia')
    digest = hashlib.sha256(binary).hexdigest()
    require(digest != MIDPOINT_BIN, 'imagen MIDPOINT anterior en lugar de PACED')
    if _images is not None:
        require(_images.setdefault(image.resolve(), digest) == digest, 'cambio de imagen PACED entre bloques')
    return digest


def check_image(path, digest):
    """Comprueba la huella declarada contra los bytes locales en cada lectura."""
    require(type(digest) is str and digest.lower() == pin_image(path), 'SHA256 de paced.bin incorrecto')


def validate(row, index, name):
    """Conserva sin excepciones los vetos de transporte, cobertura, cronologia y geometria."""
    with scope():
        return previous.validate(row, index, name)


def check_control(path, seen=None):
    """Solo los dos controles completos habilitan los bloques principales."""
    path = Path(path).with_name(CONTROL)
    with scope():
        data, invalid = twin_metrics.inspect(path, history(path) if seen is None else seen)
        require(not invalid, 'control tecnico PACED incompleto o fallido')
        return data


def _report(path):
    """Resuelve el informe solo despues de cargar el lector compartido."""
    from paced_metrics import report
    return report(path)


@contextmanager
def scope():
    """Comparte el bloqueo reentrante de MIDPOINT y restaura el contexto exterior al salir."""
    global _images
    with previous.scope():
        if _images is not None:
            yield
            return
        labels = dict(CONTROL=CONTROL, SERIES=SERIES, INVERSIONS=INVERSIONS)
        with patch.multiple(twin_host, **labels, IMAGE=IMAGE, OUTPUTS=OUTPUTS,
                            validate=validate, check_image=check_image), \
                patch.multiple(twin_metrics, **labels, history=history, report=_report,
                               check_control=check_control), \
                patch.object(twin_sessions, 'SERIES', SERIES):
            _images = {}
            try:
                yield
            finally:
                _images = None
