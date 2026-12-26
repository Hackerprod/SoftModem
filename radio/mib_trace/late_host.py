# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita el contraste de pilotos tardios sobre las mismas asignaciones de SI."""
from collections import Counter
import sys

import follow_host
import pairsib_host
import power_host
import probe_host
import reuse_host
import smooth_host
from margin_host import require
from quality_host import GRID_PRBS

ORDER = reuse_host.ORDER
INVERSE = reuse_host.INVERSE
SLOTS = reuse_host.SLOTS
CALIBRATION = reuse_host.CALIBRATION
METRICS = ('d0', 'd1', 't01', 't23a', 't23b')
COUNTS = ('n4', 'n8', 'n23')
LATE = {'i', 'b', 'applied', 'parity', 'err', *METRICS, *COUNTS}


class LateRecords(reuse_host.ReuseRecords):
    """Conserva una fila LATE por posicion sin guardar muestras ni mensajes."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['late'] = []

    def records(self, stream, start):
        """Exige la fila SMT correspondiente antes de LATE y ambas antes de RUSE."""
        group = self.row['late']
        for line in super().records(stream, start):
            if line.startswith(b'LATE'):
                require(not self.row['ruse'] and 'grid' not in self.row
                        and len(group) < len(self.row['smt']) <= self.limit, 'unexpected LATE')
                group.append(self.cd.cb.decode_counters(line, 'LATE', LATE))
                continue
            if line.startswith(b'GRID '):
                require(len(group) == len(self.row['smt']), 'incomplete LATE before GRID')
            yield line


def pilot_counts(rb, nr):
    """Cuenta actualizaciones y pilotos reservados por segmento sin cruzar DC."""
    dc = GRID_PRBS // 2
    left = max(0, min(rb + nr, dc) - rb)
    n4 = n8 = n23 = 0
    for width in (left, nr - left):
        if width:
            # Dos puertos por grupo. Solo se comparan los pilotos entre apoyos.
            n4 += 2 * (2 * width - 1)
            n8 += 4 * (width - 1)
            n23 += 2 * (width - 1)
    return n4, n8, n23


def audit_late(row, continuous=False):
    """Comprueba la asignacion programada y el contraste incluso con CRC negativo."""
    records = row['late']
    require(isinstance(records, list) and len(records) == len(row['ph']), 'incomplete LATE')
    totals = Counter(late_grants=0, late_applied=0, late_n4=0, late_n8=0, late_n23=0)
    for i, z in enumerate(records):
        require(isinstance(z, dict) and set(z) == LATE and z['i'] == i
                and all(type(v) is int and 0 <= v < 2**16 for v in z.values()),
                f'invalid LATE schema or order at {i}')
        if i < CALIBRATION:
            require(not any(z[k] for k in LATE - {'i'}), f'nonzero LATE calibration at {i}')
            continue

        # Los huecos no desplazan el turno de la pareja ni la paridad de ajuste.
        pair = (i - CALIBRATION) // 2
        b = 1 if continuous else pairsib_host.assignment(pair, row['inv'])
        require(z['b'] == b and z['parity'] == pair % 2, f'wrong LATE assignment at {i}')
        if not row['ph'][i]['grant']:
            require(not any(z[k] for k in LATE - {'i', 'b', 'parity'}),
                    f'LATE without grant at {i}')
            continue

        # Las dos ramas miden B. Solo la rama asignada determina la decodificacion.
        require(not z['err'] and z['applied'] == b, f'LATE error or application at {i}')
        require(all(z[k] <= 10000 for k in METRICS), f'invalid LATE quality at {i}')
        q = row['qual'][i]
        expected = pilot_counts(q['rb'], q['nr'])
        require(all(expected) and tuple(z[k] for k in COUNTS) == expected,
                f'missing contrast or wrong LATE geometry at {i}')
        totals.update(late_grants=1, late_applied=z['applied'],
                      late_n4=z['n4'], late_n8=z['n8'], late_n23=z['n23'])
    return totals


def audit(row, index, plan, continuous):
    """Mantiene TRACKED y SMT continuos aunque LATE alterne entre A y B."""
    stats = power_host.audit_tracking(row, index, plan)
    stats.update(smooth_host.audit_smooth(row, continuous=True))
    stats.update(probe_host.audit_probe(row))
    stats.update(reuse_host.audit_reuse(row))
    stats.update(audit_late(row, continuous))
    # El dictamen de los controles de SI y PROBE se emite sobre la serie completa.
    return stats


def configure():
    """Conserva los ocho reinicios cruzados y las inversiones de REUSE."""
    reuse_host.configure()


def validate(row, index):
    """Aplica el cruce de LATE por pareja despues de la calibracion."""
    return audit(row, index, reuse_host, continuous=False)


def report(path):
    """Incluye los reinicios sin adquisicion y los registros incompletos."""
    return smooth_host.report(path, reuse_host, validate)


def main(args):
    """Usa el mismo lector y validador en la recogida y la revision del archivo."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, LateRecords, validate, report)
    sys.exit('late_host.py PORT IMAGE OUT.json | late_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
