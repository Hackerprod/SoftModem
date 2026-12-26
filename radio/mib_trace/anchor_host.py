# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge contadores publicos y comprueba la estimacion de fase por reinicio."""
import math
import sys

import crossmix_host
import fine_host
import pairsib_host
import phase_host
import quality_host
from margin_host import require

ORDER = '23232323'
INVERSE = '00111100'
SLOTS = 96
CALIBRATION = 8
ANCH = {'i', 'b', 'hz', 'n', 'delta'}


def schedule(mode):
    """Mantiene la misma fase para las dos mitades de cada pareja del reinicio."""
    require(type(mode) is int and mode in (2, 3), 'invalid anchor mode')
    return [mode - 2] * SLOTS


class AnchorRecords(quality_host.QualityRecords):
    """Conserva el procesamiento de JOIN y QUAL y separa los contadores ANCH."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['anch'] = []

    def records(self, stream, start):
        """Rechaza las filas fuera del barrido sin ocultar errores del receptor."""
        for line in super().records(stream, start):
            if line.startswith(b'ANCH'):
                require('grid' not in self.row and len(self.row['anch']) < self.limit,
                        'unexpected ANCH')
                self.row['anch'].append(self.cd.cb.decode_counters(line, 'ANCH', ANCH))
            else:
                yield line


def estimate(row):
    """Reconstruye la media circular inicial sin consultar CRC ni las filas ANCH."""
    x = y = 0.0
    n = 0
    for i, ph in enumerate(row['ph'][:CALIBRATION]):
        q = row['qual'][i]
        phase = 2 * (row['mode'] - 2) + 4 * (i % 2)
        if (ph['grant'] and row['join'][i]['trust'] and not q['invalid']
                and ph['phase'] == phase and ph['rv'] == pairsib_host.RV[phase]):
            angle = q['angle'] / 1000.0
            x += math.cos(angle)
            y += math.sin(angle)
            n += 1
    if x == 0 and y == 0:
        return n, 0
    # Igual que lround de C los empates se alejan de cero en ambos signos.
    fraction, whole = math.modf(1000.0 * math.atan2(y, x) / math.pi)
    return n, int(whole) + (fraction >= 0.5) - (fraction <= -0.5)


def validate(row, index):
    """Audita las posiciones asignadas aunque falten capturas o no haya piloto."""
    require(type(index) is int and 0 <= index < len(ORDER)
            and type(row['index']) is int, 'invalid anchor reset')
    quality_host.validate(row, index)
    anchors = row['anch']
    require(isinstance(anchors, list) and len(anchors) == len(row['ph']), 'incomplete ANCH')
    n, delta = estimate(row)
    for i, a in enumerate(anchors):
        require(isinstance(a, dict) and set(a) == ANCH and all(type(v) is int for v in a.values())
                and a['i'] == i, f'invalid ANCH schema or order at {i}')
        if i < CALIBRATION:
            require(not any(a[k] for k in ANCH - {'i'}), f'nonzero ANCH calibration at {i}')
            continue
        # El patron ABBA se asigna por pareja programada incluso con delta cero.
        pair = (i - CALIBRATION) // 2
        b = int(pair % 4 in (1, 2)) ^ row['inv']
        require(a['b'] == b, f'wrong ANCH assignment at {i}')
        require(a['n'] == n and a['delta'] == delta, f'wrong ANCH estimate at {i}')
        require(a['hz'] == b * delta, f'wrong ANCH correction at {i}')


def configure():
    """Usa el mismo plan fijo y conserva la suma habilitada en todas las parejas."""
    quality_host.configure()
    fine_host.ORDER = ORDER
    fine_host.INVERSE = INVERSE
    crossmix_host.schedule = phase_host.schedule = schedule
    pairsib_host.validate = validate


def main(args):
    """Reutiliza el registro de todos los reinicios y permite la auditoria offline."""
    configure()
    if len(args) == 1:
        return pairsib_host.report(args[0])
    if len(args) == 3:
        original = pairsib_host.JoinRecords
        pairsib_host.JoinRecords = AnchorRecords
        try:
            return pairsib_host.run(*args)
        finally:
            pairsib_host.JoinRecords = original
    sys.exit('anchor_host.py PORT IMAGE OUT.json | anchor_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
