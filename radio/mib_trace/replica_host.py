# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge REP y comprueba la concordancia de dos ramas sobre SI publica."""
from collections import Counter
import sys

import follow_host
import probe_host
import smooth_host
from margin_host import require


ORDER = probe_host.ORDER
INVERSE = probe_host.INVERSE
SLOTS = probe_host.SLOTS
CALIBRATION = probe_host.CALIBRATION
REP = {'i', 'ra', 'rb', 'ea', 'eb', 'da', 'db', 'za', 'zb', 'n', 'err'}
VALUES = REP - {'i', 'err'}
SCALE = 10000


class ReplicaRecords(probe_host.ProbeRecords):
    """Usa el lector PROBE y acepta un bloque REP despues de SMT y antes de GRID."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['rep'] = []

    def records(self, stream, start):
        """Conserva cada estado de error y rechaza registros sobrantes o tardios."""
        grid_seen = 'grid' in self.row
        for line in super().records(stream, start):
            if line.startswith(b'REP'):
                group = self.row['rep']
                require(not grid_seen and len(self.row['smt']) == self.limit
                        and len(group) < self.limit, 'unexpected REP')
                group.append(self.cd.cb.decode_counters(line, 'REP', REP))
            else:
                if line.startswith(b'GRID '):
                    grid_seen = True
                yield line


def audit_arm(record, arm):
    """Valida las unidades enteras y excluye pares con ceros del recuento de signos."""
    rho, energy, opposite, zero = (record[key + arm] for key in 'redz')
    n = record['n']
    where = f"at {record['i']} arm {arm}"
    require(0 <= zero < n and 0 <= opposite <= n - zero, 'invalid REP pairs ' + where)
    require(-SCALE <= rho <= SCALE and 0 <= energy <= 2 * SCALE
            and rho + energy <= SCALE + 2, 'invalid REP energy or cosine ' + where)
    if not opposite:
        require(not energy and rho >= 0, 'REP without opposite signs ' + where)
    if opposite == n - zero:
        require(rho <= 0, 'positive REP cosine with all signs opposite ' + where)


def audit_replica(row):
    """Separa ausencias y errores de las mediciones validas sin seleccionar por CRC."""
    records = row['rep']
    require(isinstance(records, list) and len(records) == len(row['ph']), 'incomplete REP')
    totals = Counter(rep_rows=len(records), rep_grants=0, rep_measured=0, rep_errors=0)
    for i, record in enumerate(records):
        require(isinstance(record, dict) and set(record) == REP and record['i'] == i
                and all(type(v) is int for v in record.values())
                and 0 <= record['err'] <= 5, f'invalid REP schema or order at {i}')
        err = record['err']
        if not row['ph'][i]['grant']:
            require(not err and not any(record[k] for k in VALUES), f'REP without grant at {i}')
            continue

        # QUAL ya verifica ambos recuentos contra PRB, CFI y la reserva central.
        totals['rep_grants'] += 1
        q = row['qual'][i]
        bits = q['n0'] + q['n1']
        distinct = 3 * (q['k'] + 4)
        eligible = distinct < bits <= 2 * distinct
        if err:
            require(not any(record[k] for k in VALUES), f'nonempty REP error at {i}')
            require(err != 1 or not eligible, f'wrong REP geometry rejection at {i}')
            totals['rep_errors'] += 1
            totals[f'rep_err{err}'] += 1
            continue

        require(eligible and record['n'] == bits - distinct, f'invalid REP geometry at {i}')
        for arm in 'ab':
            audit_arm(record, arm)
        totals['rep_measured'] += 1
    return totals


def configure():
    """Comparte fases, orden e inversiones con PROBE."""
    probe_host.configure()


def validate(row, index):
    """Conserva todas las comprobaciones de PROBE antes de contrastar REP con PH y QUAL."""
    stats = probe_host.validate(row, index)
    stats.update(audit_replica(row))
    return stats


def report(path):
    """Incluye los ocho reinicios y distingue integridad del registro de cobertura."""
    return smooth_host.report(path, probe_host, validate)


def main(args):
    """Comparte la misma validacion entre la recogida y la auditoria de un archivo."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, ReplicaRecords, validate, report)
    sys.exit('replica_host.py PORT IMAGE OUT.json | replica_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
