# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge SOLO y contrasta cada sombra con la decision primaria de la misma pareja."""
from collections import Counter
from contextlib import contextmanager
import hashlib
from pathlib import Path
import sys
from unittest.mock import patch

import confirmhold_host as prior
from confirmhold_host import CALIBRATION, INVERSE, ORDER, SLOTS
import fine_host
import follow_host
from margin_host import require
import solo_wire
from solo_wire import PAIRS, pairs
from truth_metrics import ERRORS

CONTROL = 'solocheck.json'
SERIES = ('solo_a.json', 'solo_b.json')
OUTPUTS = {CONTROL: '23', **dict.fromkeys(SERIES, ORDER)}
IMAGE = 'solo.bin'
UPER, PREFIX, IDENTITY, ERROR = 16, 32, 64, 128
CONTROL_SLOTS = tuple(j for j in range(PAIRS) if j % 8 in (0, 2))


class SoloRecords(prior.ConfirmHoldRecords):
    """Conserva el lector original y aparta SO1 antes de los contadores de cierre."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['solo'] = dict(packets=[], count=None, err=None)

    def records(self, stream, start):
        """No permite mezclar las rondas ni guardar lineas de terminal."""
        saved = self.row['solo']
        for line in super().records(stream, start):
            if line.lstrip().startswith(b'SO1'):
                solo_wire.consume(self.row, line)
                continue
            if saved['packets'] or saved['count'] is not None or self.row['transport']['count'] is not None:
                require(saved['count'] is not None and self.row['transport']['count'] is not None,
                        'secuencia SO1 SO1END Y1 incompleta')
            yield line


@contextmanager
def configure(order):
    """Los controles son el prefijo de dos reinicios del ensayo continuo."""
    require(order in OUTPUTS.values() and (ORDER, INVERSE, SLOTS, CALIBRATION, PAIRS,
            len(CONTROL_SLOTS)) == ('2323', '0000', 104, 8, 48, 12), 'calendario SOLO incorrecto')
    with prior.configure(), patch.object(fine_host, 'ORDER', order), \
            patch.object(fine_host, 'INVERSE', INVERSE[:len(order)]):
        yield


def check_image(path, digest):
    """Vincula la huella al binario de la misma carpeta antes de cada bloque."""
    image = Path(path).with_name(IMAGE)
    require(type(digest) is str and digest.lower() == hashlib.sha256(image.read_bytes()).hexdigest(),
            'SHA256 de solo.bin incorrecto')


def is_control(row, j):
    """La suma siempre precede al control aunque coincida con un turno reservado."""
    second = row['join'][CALIBRATION + 2*j + 1]
    return j in CONTROL_SLOTS and bool(second['trust']) and not second['used']


def check_primary(row):
    """Exige la suma cuando corresponde y comprueba tambien las parejas de calibracion."""
    ph, joins, quality = (row[k] for k in ('ph', 'join', 'qual'))
    for i in range(1, SLOTS, 2):
        # CONFIRMHOLD ya comprueba cada fase, RV, asignacion, CRC, UPER y mascara.
        a, b = joins[i-1:i+1]
        expected = (a['trust'] and b['trust'] and not ph[i-1]['crc']
                    and quality[i-1]['k'] == quality[i]['k']
                    and ph[i]['step'] == 2 and ph[i]['dt'] > 0)
        require(b['used'] == expected, f'suma omitida o indebida en PH{i}')
    gap, si, full = row['gap'], row['si'], row['full']
    early = sum(gap[f'i{k}'] for k in range(1, 5))
    late = sum(gap[f'i{k}'] for k in range(5, 9))
    require(gap['mode'] == 0 and (gap['ub'], gap['ur']) == (early, late)
            and early + late == si['si_crc'] == si['sib1'] == full['status0']
            and not any(full[f'status{k}'] for k in range(1, 5)),
            'decision primaria GAP SI FULL incoherente')
    require(not row['sched']['errors'] and not row['dual']['busy']
            and row['batch']['only'] == 1, 'veto de calendario o trabajadores')


def check_shadows(row):
    """Reconstruye los turnos sin usar el desenlace para seleccionar controles."""
    totals, iterations = Counter(SO1=solo_wire.COPIES), Counter()
    for j, (state, cycles) in enumerate(pairs(row)):
        i = CALIBRATION + 2*j + 1
        b = row['join'][i]
        control = is_control(row, j)
        if not control and not b['used']:
            require((state, cycles) == (0, 0), f'sombra no solicitada en pareja {j}')
            continue
        code = state & 15
        require(1 <= code <= 9 and not state & ERROR and cycles > 0,
                f'sombra ausente o fallida en pareja {j}')
        valid = code <= 8
        require(bool(state & UPER) == bool(state & PREFIX) == valid,
                f'CRC prefijo o UPER inconsistente en pareja {j}')
        identity = control or (valid and b['accepted'])
        require(bool(state & IDENTITY) == identity, f'identidad SO1 incorrecta en pareja {j}')
        if control:
            require(valid == b['accepted'], f'repeticion con resultado distinto en pareja {j}')
            iterations[code] += 1
            totals['controles'] += 1
            totals['paridad' + str(row['span'][i]['parity'])] += 1
        else:
            totals['sumas'] += 1
            totals[f"{b['accepted']}{int(valid)}"] += 1
        totals['sombras'] += 1
    # La placa verifica la iteracion exacta por control. GAP solo publica su histograma.
    gap = row['gap']
    require(all(n <= gap['x' if code == 9 else f'i{code}'] for code, n in iterations.items()),
            'iteraciones de control incompatibles con GAP')
    require(all(1 <= totals[f'paridad{p}'] <= 6 for p in (0, 1)),
            'falta control de identidad por paridad')
    return totals


def validate(row, index):
    """Reproduce ambas rondas y los vetos heredados sin exigir que pasara CONFIRMHOLD."""
    try:
        counts = prior.validate(row, index)
        check_primary(row)
        counts.update(check_shadows(row))
        return counts
    except ValueError:
        raise
    except ERRORS as exc:
        raise ValueError('registro SOLO no verificable') from exc


def report(path):
    """El control tecnico y los dos bloques tienen dictamenes separados."""
    from solo_metrics import report as verdict
    return 0 if verdict(path) else 2


def main(args):
    """Verifica imagen y control antes del lector sin condicionar B a los aciertos de A."""
    if len(args) == 1:
        return report(args[0])
    if len(args) != 3:
        sys.exit('solo_host.py PORT solo.bin {solocheck.json,solo_a.json,solo_b.json} | solo_host.py OUT.json')
    image, path = map(Path, args[1:])
    order = OUTPUTS.get(path.name)
    require(order is not None, 'salida SOLO incorrecta')
    require(image.name == IMAGE and image.resolve().parent == path.resolve().parent,
            'se requiere solo.bin en la carpeta de salida')
    require(not path.exists(), 'no se puede sustituir un bloque SOLO')
    if path.name in SERIES:
        from solo_metrics import check_control
        check_control(path)
    # FOLLOW usa creacion exclusiva y guarda cada intento en su indice sin reintentos.
    with configure(order):
        return follow_host.run(*args, SoloRecords, validate, report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, *ERRORS) as exc:
        sys.exit(str(exc) if isinstance(exc, ValueError) else 'No se pudo verificar SOLO')
