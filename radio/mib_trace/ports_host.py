# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita las cuatro combinaciones de actualizacion de pilotos de SI publica."""
from collections import Counter
import sys

import follow_host
import late_host
import power_host
import probe_host
import reuse_host
import smooth_host
from margin_host import require

ORDER = reuse_host.ORDER
INVERSE = reuse_host.INVERSE
SLOTS = reuse_host.SLOTS
CALIBRATION = reuse_host.CALIBRATION
METRICS = late_host.METRICS
COUNTS = late_host.COUNTS
PORT_FIELDS = ('i', 'mask', 'used', 'parity', 'done', 'err', *METRICS, *COUNTS)
PORT = set(PORT_FIELDS)


class PortsRecords(reuse_host.ReuseRecords):
    """Conserva solo los contadores PORT de cada posicion junto a los grupos previos."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['port'] = []

    def records(self, stream, start):
        """Exige SMT antes de PORT y comprueba el orden de los campos en el enlace."""
        group = self.row['port']
        for line in super().records(stream, start):
            if line.startswith(b'PORT'):
                require(not self.row['ruse'] and 'grid' not in self.row
                        and len(group) < len(self.row['smt']) <= self.limit, 'unexpected PORT')
                record = self.cd.cb.decode_counters(line, 'PORT', PORT)
                require(tuple(record) == PORT_FIELDS and record['i'] == len(group),
                        'wrong PORT field or row order')
                group.append(record)
                continue
            if line.startswith(b'GRID '):
                require(len(group) == len(self.row['smt']), 'incomplete PORT before GRID')
            yield line


def assignment(i, mode, inv):
    """Fija mascara y paridad por pareja programada aunque falte una observacion."""
    if i < CALIBRATION:
        return 0, 0
    pair = (i - CALIBRATION) // 2
    block, position = divmod(pair, 4)
    mask = ((0, 1, 3, 2)[position] + 2 * block + 2 * (mode - 2) + inv) & 3
    parity = ((position >> 1) ^ (block >> 1) ^ inv) & 1
    return mask, parity


def audit_ports(row):
    """Verifica ambas predicciones en cada grant incluso cuando falla el CRC."""
    records = row['port']
    require(isinstance(records, list) and len(records) == len(row['ph']), 'incomplete PORT')
    totals = Counter(port_grants=0, port_n4=0, port_n8=0, port_n23=0)
    for i, z in enumerate(records):
        require(isinstance(z, dict) and set(z) == PORT and z['i'] == i
                and all(type(v) is int and 0 <= v < 2**16 for v in z.values()),
                f'invalid PORT schema or order at {i}')
        if i < CALIBRATION:
            require(not any(z[k] for k in PORT - {'i'}), f'nonzero PORT calibration at {i}')
            continue

        mask, parity = assignment(i, row['mode'], row['inv'])
        require(z['mask'] == mask and z['parity'] == parity, f'wrong PORT assignment at {i}')
        if not row['ph'][i]['grant']:
            require(not any(z[k] for k in PORT - {'i', 'mask', 'parity'}),
                    f'PORT without grant at {i}')
            continue

        # done distingue la reconstruccion de control de una fila sin procesar.
        require(z['done'] == 1 and z['used'] == mask and not z['err'],
                f'PORT error or application at {i}')
        require(all(z[k] <= 10000 for k in METRICS), f'invalid PORT quality at {i}')
        q = row['qual'][i]
        expected = late_host.pilot_counts(q['rb'], q['nr'])
        require(all(expected) and tuple(z[k] for k in COUNTS) == expected,
                f'missing contrast or wrong PORT geometry at {i}')

        # El bit bajo controla los puertos 0 y 1. El simbolo 8 solo puede cambiar D1.
        smt = row['smt'][i]
        if mask & 1 == 0:
            require(z['d0'] == smt['d0'], f'PORT SMT D0 mismatch at {i}')
        if mask == 0:
            require(z['d1'] == smt['d1'], f'PORT SMT D1 mismatch at {i}')
        totals.update(port_grants=1, port_n4=z['n4'], port_n8=z['n8'], port_n23=z['n23'])
    return totals


def configure():
    """Conserva el calendario de ocho reinicios e inversiones de REUSE."""
    reuse_host.configure()


def validate(row, index):
    """Mantiene TRACKED y SMT continuos y conserva los controles de PROBE y REUSE."""
    stats = power_host.audit_tracking(row, index, reuse_host)
    stats.update(smooth_host.audit_smooth(row, continuous=True))
    stats.update(probe_host.audit_probe(row))
    stats.update(reuse_host.audit_reuse(row))
    stats.update(audit_ports(row))
    return stats


def report(path):
    """Informa de la integridad de cada reinicio sin omitir los intentos fallidos."""
    return smooth_host.report(path, reuse_host, validate)


def main(args):
    """Usa el mismo validador al recoger contadores y al revisar el archivo."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, PortsRecords, validate, report)
    sys.exit('ports_host.py PORT IMAGE OUT.json | ports_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
