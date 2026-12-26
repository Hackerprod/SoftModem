# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge TWIN y valida el programa fijo sin condicionar la admision a aciertos."""
from collections import Counter
from contextlib import contextmanager
from fractions import Fraction
from functools import partial
import hashlib
from itertools import product
from pathlib import Path
import sys
from unittest.mock import patch

import angle_host
import confirmhold_host as prior
from confirmhold_host import CALIBRATION, ORDER, SLOTS
import fine_host
import follow_host
import hold_host
from hold_host import JOIN, RV, validate_join as original_join
from margin_host import require
from probe_host import CPU_MHZ
import reusehold_host
from solo_host import check_primary
from truth_metrics import ERRORS
import twin_wire as wire
from twin_wire import PAIRS

CONTROL = 'twincheck.json'
SERIES = ('twin_a.json', 'twin_b.json')
OUTPUTS = {CONTROL: '23', **dict.fromkeys(SERIES, ORDER)}
INVERSIONS = {CONTROL: '00', SERIES[0]: '0011', SERIES[1]: '1100'}
IMAGE = 'twin.bin'
FIELDS = (angle_host.FIELDS - {'angle'}) | {'twin'}
TICK = 20000 * CPU_MHZ
STEPS = (0,) + (2,) * (CALIBRATION-1) + (6,) * (SLOTS-CALIBRATION)


class TwinRecords(prior.ConfirmHoldRecords):
    """Aparta las dos rondas T1 antes de Y1 y mantiene los controles del receptor."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['twin'] = dict(packets=[], count=None, err=None)

    def records(self, stream, start):
        """Acepta solo los contadores previstos y reenvia al lector los eventos de placa."""
        for line in super().records(stream, start):
            if line.lstrip().startswith(b'T1'):
                if line.startswith(b'T1 '):
                    require(len(self.row['probe']) == 4, 'sondeos incompletos antes de T1')
                wire.consume(self.row, line)
                continue
            if line.startswith((b'ERR', b'Guru', b'assert', b'READY', b'ESP-ROM')):
                yield line
                continue
            require(line.startswith(angle_host.TAGS), 'paquete incompatible con TWIN')
            require(self.row['twin']['count'] is not None and self.row['transport']['count'] is not None,
                    'secuencia T1 T1END Y1 Y1END incompleta')
            yield line


def validate_join(ph, joins, i, phase):
    """Conserva HOLD en calibracion y aplica su decision estricta sin mezcla despues."""
    p, j = ph[i], joins[i]
    # La fase se mide aun sin asignacion. Solo RV queda ausente en ese caso.
    require(p['phase'] == phase and p['rv'] == (RV[phase] if p['grant'] else -1),
            f'fase o RV incorrecto en PH{i}')
    if i < CALIBRATION:
        original_join(ph, joins, i, phase)
        return
    # Misma auditoria que HOLD sobre la fila real. Sin mezcla nunca hay segunda fuente.
    require(isinstance(j, dict) and set(j) == JOIN and all(type(v) is int for v in j.values())
            and j['i'] == i and all(j[k] in (0, 1) for k in JOIN - {'i'}),
            f'esquema JOIN en PH{i}')
    require(not j['mix'] and not j['used'], f'mezcla JOIN fuera de calibracion en PH{i}')
    require(not j['trust'] or (p['work'] and not p['veto']), f'asignacion JOIN en PH{i}')
    valid = p['phase'] == phase and p['rv'] == RV[phase]
    require(j['accepted'] == (valid and p['crc'] and p['uper'] and j['trust'])
            and (not j['accepted'] or (p['work'] and valid)), f'aceptacion JOIN en PH{i}')


@contextmanager
def configure(name):
    """Restaura el calendario, la inversion y el lector de HOLD aun tras un rechazo."""
    require(name in OUTPUTS and (ORDER, SLOTS, CALIBRATION, PAIRS, CPU_MHZ) == ('2323', 104, 8, 48, 240),
            'calendario TWIN incorrecto')
    order, inverse = OUTPUTS[name], INVERSIONS[name]
    with prior.configure(), patch.object(fine_host, 'ORDER', order), \
            patch.object(fine_host, 'INVERSE', inverse), patch.object(reusehold_host, 'INVERSE', inverse), \
            patch.object(hold_host, 'validate_join', validate_join):
        yield


def check_image(path, digest):
    """Exige el mismo binario local para el control y cada bloque."""
    image = Path(path).with_name(IMAGE)
    require(type(digest) is str and digest.lower() == hashlib.sha256(image.read_bytes()).hexdigest(),
            'SHA256 de twin.bin incorrecto')


def grid_period(ph):
    """Interseca limites abiertos exactos de todos los pares de instantes de la rejilla."""
    require(len(ph) == SLOTS and ph[0]['step'] == ph[0]['dt'] == 0, 'origen de rejilla TWIN')
    points = [(0, 0)]
    lower, upper = (0, 1), (0, 0)
    for i, p in enumerate(ph[1:], 1):
        s, dt = p['step'], p['dt']
        require(s == STEPS[i] and dt > 0, f'paso o intervalo TWIN en PH{i}')
        gap = dt + p['offset'] - ph[i-1]['offset']
        require(2 * abs(gap - s*TICK) < TICK, f'paso ambiguo o incorrecto en PH{i}')
        step, time = points[-1][0] + s, points[-1][1] + gap
        # El error de restar dos instantes redondeados es estrictamente menor de un ciclo.
        for before, start in points:
            distance, ticks = step - before, time - start
            if (ticks-1) * lower[1] > lower[0] * distance:
                lower = ticks-1, distance
            if not upper[1] or (ticks+1) * upper[1] < upper[0] * distance:
                upper = ticks+1, distance
        require(lower[0] * upper[1] < upper[0] * lower[1], f'rejilla incompatible hasta PH{i}')
        points.append((step, time))
    require(points[-1][0] == 590, 'longitud de rejilla TWIN')
    return Fraction(*lower), Fraction(*upper)


def check_hyper(row):
    """Contrasta los cambios de epoca contra la primera aceptacion sin exigir mensajes iguales."""
    hyp, full = row['hyp'], row['full']
    h = [hyp[f'h{i}'] for i in range(10)]
    accepted = [p['i'] for p in row['ph'] if p['uper']]
    n = len(accepted)
    require(0 <= hyp['present'] <= n and min(h) >= 0 and not hyp['uncertain']
            and not any(h[k] for k in (4, 5, 7, 9)), 'veto HYP de giro SFN')
    require(sum(h[:6]) == full['cmp'] == max(0, n-1)
            and h[2] == h[8] and h[3] == h[6]
            and h[2]+h[3] <= max(0, hyp['present']-1)
            and h[0] <= max(0, n-hyp['present']-1)
            and not (h[0] and (h[2] or h[3])), 'totales HYP incompatibles')
    if n < 2 or h[1] or hyp['present'] != n:
        return
    # HYP compara con la primera lectura aceptada, no con la anterior.
    # El contador h6 agrega una y dos vueltas. Se prueba compatibilidad sin inferir el SFN.
    frames = [2 * sum(STEPS[:i+1]) for i in accepted]
    phase = row['ph'][0]['phase']
    possible = {sum((start+t)//1024 > (start+frames[0])//1024 for t in frames[1:])
                for start in range(phase, 1024, 8)}
    require(h[6] in possible, 'giro SFN incompatible con la rejilla TWIN')


def check_coverage(row, values):
    """Exige identidades y contrastes en las ocho combinaciones de orden, fase y paridad."""
    planned, observed = Counter(), Counter()
    for i, x in enumerate(values, CALIBRATION):
        j, h = divmod(i-CALIBRATION, 2)
        key = (wire.identity(j), wire.weighted(j, row['inv'], h),
               row['ph'][i]['phase'], row['span'][i]['parity'])
        planned[key] += 1
        if x is not None:
            observed[key] += 1
    phase = 2 * (row['mode'] - 2)
    cells = product((False, True), (False, True), (phase, phase+4), (0, 1))
    require(planned == {k: 2 if k[0] else 10 for k in cells}, 'desequilibrio de plan TWIN')
    for key in planned:
        require(observed[key] > 0, f'falta cobertura TWIN identidad orden fase paridad {key}')
    return observed


def validate(row, index, name):
    """Audita la ruta primaria y ambas decisiones, sin filtrar por el saldo U W."""
    try:
        require(name in OUTPUTS and type(index) is int and 0 <= index < len(OUTPUTS[name]),
                'indice TWIN fuera del plan')
        require(isinstance(row, dict) and row.get('status') == 'complete', 'reinicio incompleto')
        require(FIELDS <= row.keys() <= FIELDS | {'lab', 'seconds'} and row['trace'] == []
                and type(row['plan']) is int, 'esquema de sesion incompatible con TWIN')
        require(all(isinstance(row[k], dict) and all(type(v) is int for v in row[k].values())
                    for k in angle_host.SUMMARY), 'contadores TWIN no enteros')
        require(type(row['inv']) is int and row['inv'] == int(INVERSIONS[name][index]),
                'inversion TWIN fuera del plan')
        with configure(name):
            counts = prior.validate(row, index)
        check_primary(row)
        grid_period(row['ph'])
        require(row['grid']['skips'] == 487 and row['dual']['total'] < 2**64,
                'duracion o saltos TWIN incorrectos')
        check_hyper(row)
        values = wire.unpack(row)
        coverage = check_coverage(row, values)
        ids = sum(n for k, n in coverage.items() if k[0])
        present = sum(coverage.values())
        counts.update(T1=wire.COPIES, completas=present, ausentes=len(values)-present,
                      identidades=ids, comparaciones=present-ids)
        return counts
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro TWIN no verificable') from exc


def report(path):
    """La salida tecnica queda separada de la direccion descriptiva."""
    from twin_metrics import report as verdict
    return 0 if verdict(path) else 2


def main(args):
    """Verifica procedencia antes del puerto. FOLLOW crea en exclusiva y conserva los fallos."""
    if len(args) != 3:
        sys.exit('twin_host.py PORT twin.bin {twincheck.json,twin_a.json,twin_b.json}')
    image, path = map(Path, args[1:])
    require(path.name in OUTPUTS, 'archivo TWIN desconocido')
    require(image.name == IMAGE and image.resolve() == path.with_name(IMAGE).resolve(),
            'se requiere twin.bin en la carpeta de salida')
    require(not path.exists(), 'no se puede sustituir un bloque TWIN')
    from twin_metrics import prerequisites
    prerequisites(path)
    with configure(path.name):
        return follow_host.run(*args, TwinRecords, partial(validate, name=path.name), report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, *ERRORS) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else 'No se pudo verificar TWIN')
