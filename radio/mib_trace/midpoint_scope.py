# SPDX-License-Identifier: AGPL-3.0-or-later
"""Comparte T1 y Y1 con TWIN y limita los cambios del lector al contexto MIDPOINT."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
from threading import RLock
from typing import NamedTuple
from unittest.mock import patch

import angle_metrics as archive
from boundary_metrics import load as read_json
from margin_host import require
from probe_host import CPU_MHZ, RAW_SAMPLES
import span_wire
from truth_metrics import ERRORS
import twin_host
from twin_host import CALIBRATION, ORDER, PAIRS, SLOTS
from twin_host import CONTROL as TWIN_CONTROL, IMAGE as TWIN_IMAGE, validate as twin_validate
import twin_metrics
from twin_metrics import history as twin_history
import twin_sessions
import twin_wire as wire

CONTROL = 'midpointcheck.json'
SERIES = ('midpoint_a.json', 'midpoint_b.json')
OUTPUTS = {CONTROL: '23', **dict.fromkeys(SERIES, ORDER)}
INVERSIONS = {CONTROL: '00', SERIES[0]: '0011', SERIES[1]: '1100'}
IMAGE = 'midpoint.bin'
HISTORY = {archive.SHORT: 72, SLOTS: 22}
INPUT_PER_US = 16
SUBFRAME = 15360
CP_RADIUS = 400
FIRST_CP = 80
_LOCK = RLock()
_images = None


def advance():
    """Verifica las unidades y calcula los ciclos antes de la marca solicitada."""
    spare = RAW_SAMPLES - 1000 * INPUT_PER_US
    divisor = 2 * INPUT_PER_US
    require(CPU_MHZ == 240 and RAW_SAMPLES == 16380 and INPUT_PER_US == 16
            and 1000 * INPUT_PER_US * 24 == SUBFRAME * 25 and CPU_MHZ % INPUT_PER_US == 0
            and spare > 0 and spare % 2 == 0 and spare * CPU_MHZ % divisor == 0,
            'geometria o unidades MIDPOINT incompatibles')
    return spare * CPU_MHZ // divisor


class Window(NamedTuple):
    """Posiciones de entrada y margenes en el banco original sin recortar los extremos."""
    i: int
    offset: int
    latency: int
    nominal: int
    lock: int
    cp: int
    start: int
    left: int
    first_fft: int
    last: int
    right: int
    grant: int
    veto: int

    @property
    def issues(self):
        """Mantiene independientes la marca, el prefijo y los extremos de la FFT."""
        faults = []
        if self.offset < 0 or self.latency < 0:
            faults.append('offset')
        if self.lock not in (0, 1) or (not self.lock and self.cp) or abs(self.cp) > CP_RADIUS:
            faults.append('ajuste sin referencia o fuera de busqueda')
        if self.left < 0:
            faults.append('prefijo izquierdo')
        if self.first_fft < 0 or self.right < 0:
            faults.append('FFT fuera del banco')
        return tuple(faults)


def window(p):
    """Redondea una sola vez el offset real y exige el vecino de interpolacion final."""
    keys = ('i', 'offset', 'cp', 'lock', 'grant', 'veto')
    require(isinstance(p, dict) and all(type(p.get(k)) is int for k in keys),
            'campos de geometria PH no enteros')
    offset, cp = p['offset'], p['cp']
    nominal = (8 * offset + 62) // 125
    start = nominal + cp
    left = 25 * start // 24
    first_fft = 25 * (start + FIRST_CP) // 24
    last = (25 * (start + SUBFRAME - 1) + 23) // 24
    return Window(p['i'], offset, advance()-offset, nominal, p['lock'], cp, start,
                  left, first_fft, last, RAW_SAMPLES-1-last, p['grant'], p['veto'])


def geometry(row):
    """Reconstruye las 104 PH contra ambas rondas Y1 aun cuando T1 tenga un veto."""
    try:
        stats = span_wire.audit_transport(row, SLOTS)
        require(stats['y1_packets'] == 2*SLOTS and not stats['y1_missing']
                and not stats['y1_damaged'], 'geometria sin las dos rondas Y1')
        mhz = row['grid']['mhz']
        require(type(mhz) is int and mhz == CPU_MHZ, 'reloj de geometria MIDPOINT incorrecto')
        return tuple(window(p) for p in row['ph'])
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('geometria MIDPOINT no verificable') from exc


def check_geometry(row):
    """Un solo indice fuera del banco veta el reinicio sin sustituir la correccion."""
    windows = geometry(row)
    bad = [w for w in windows if w.issues]
    if bad:
        first = bad[0]
        raise ValueError(f'geometria MIDPOINT PH{first.i} {", ".join(first.issues)} '
                         f'inicio {first.start} posiciones invalidas {len(bad)}')
    return windows


def pin_image(path):
    """Vincula el control y los dos bloques al mismo binario local durante la lectura."""
    image = Path(path).with_name(IMAGE)
    binary = image.read_bytes()
    require(binary, 'imagen MIDPOINT vacia')
    actual = hashlib.sha256(binary).hexdigest()
    if _images is not None:
        require(_images.setdefault(image.absolute(), actual) == actual,
                'cambio de imagen MIDPOINT entre bloques')
    return actual


def check_image(path, digest):
    """Exige que tambien la huella declarada en el archivo sea correcta."""
    require(type(digest) is str and digest.lower() == pin_image(path),
            'SHA256 de midpoint.bin incorrecto')


def history(path):
    """Reserva todo TWIN previo incluyendo los dos envios del control vetado."""
    seen = twin_history(path)
    path = Path(path).with_name(TWIN_CONTROL)
    data = read_json(path)
    require(isinstance(data, dict) and set(data) == {'order', 'sessions', 'sha256'}
            and data['order'] == '23' and isinstance(data['sessions'], list)
            and len(data['sessions']) == 2, 'historico twincheck incompleto')
    digest = hashlib.sha256(path.with_name(TWIN_IMAGE).read_bytes()).hexdigest()
    require(type(data['sha256']) is str and data['sha256'].lower() == digest,
            'SHA256 historico de twin.bin incorrecto')
    for i, row in enumerate(data['sessions']):
        require(isinstance(row, dict) and type(row.get('index')) is int and row['index'] == i+1
                and row.get('mode') == i+2 and row.get('inv') == 0,
                'orden historico de twincheck incorrecto')
        # Exigir integridad del transporte sin convertir el fallo tecnico en una admision.
        try:
            stats = span_wire.audit_transport(row, SLOTS)
            require(stats['y1_packets'] == 2*SLOTS and not stats['y1_damaged']
                    and not stats['y1_missing'], 'rondas Y1 historicas de twincheck incompletas')
            wire.packets(row, diagnostic=True)
        except ValueError:
            raise
        except ERRORS as exc:
            raise ValueError('historico twincheck no verificable') from exc
        current = archive.sweeps(row, SLOTS, archived=True)
        require(all(len(group) == 1 for group in current.values()),
                'barrido Y1 historico de twincheck incompleto o contradictorio')
        require(not archive.reserve(seen, current), 'prefijo Y1 historico repetido en twincheck')
    require({k: len(v) for k, v in seen.items()} == HISTORY, 'reserva historica MIDPOINT incompleta')
    return seen


def validate(row, index, name):
    """Usa el validador original por referencia fija y suma el veto geometrico."""
    with scope():
        counts = twin_validate(row, index, name)
        check_geometry(row)
        return counts


def check_control(path, seen=None):
    """Ambos controles deben satisfacer la geometria ademas del calendario y T1."""
    path = Path(path).with_name(CONTROL)
    with scope():
        data, invalid = twin_metrics.inspect(path, history(path) if seen is None else seen)
        require(not invalid, 'control tecnico MIDPOINT incompleto o fallido')
        return data


def _report(path):
    """Dirige incluso las llamadas al lector compartido al informe de este protocolo."""
    from midpoint_metrics import report
    return report(path)


@contextmanager
def scope():
    """Restaura todos los nombres compartidos al salir del contexto exterior."""
    global _images
    with _LOCK:
        if _images is not None:
            yield
            return
        labels = dict(CONTROL=CONTROL, SERIES=SERIES, INVERSIONS=INVERSIONS)
        with patch.multiple(twin_host, **labels, OUTPUTS=OUTPUTS, IMAGE=IMAGE,
                            check_image=check_image, validate=validate), \
                patch.multiple(twin_metrics, **labels, history=history, report=_report,
                               check_control=check_control), \
                patch.object(twin_sessions, 'SERIES', SERIES):
            _images = {}
            try:
                yield
            finally:
                _images = None
