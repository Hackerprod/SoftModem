# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita la reutilizacion del simbolo 1 en SI publica y su control SF6."""
from collections import Counter
import sys

import follow_host
import probe_host
import smooth_host
from margin_host import require
from quality_host import GRID_PRBS

ORDER = probe_host.ORDER
INVERSE = probe_host.INVERSE
SLOTS = probe_host.SLOTS
CALIBRATION = probe_host.CALIBRATION
SUBFRAMES = (5, 6)
COUNTERS = ('calls', 'active', 'fail', 'bins', 'diff', 'want2', 'want3',
            'used2', 'used3', 'llr', 'bad')
RUSE = {'sf', 'shadow', *COUNTERS}
USED_BINS = GRID_PRBS * 12
LLR_PER_REG = 8
# batch_mask limita cada CFI a 16 CCE de 9 REG antes de consultar el mapa.
MAX_REGS = 16 * 9


class ReuseRecords(probe_host.ProbeRecords):
    """Separa las dos filas de contadores sin almacenar muestras ni mensajes."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['ruse'] = []

    def records(self, stream, start):
        """Exige ambas filas antes de GRID aunque no se haya intentado SI."""
        group = self.row['ruse']
        grid_seen = 'grid' in self.row
        for line in super().records(stream, start):
            if line.startswith(b'RUSE'):
                require(not grid_seen and len(group) < len(SUBFRAMES), 'unexpected RUSE')
                expected = SUBFRAMES[len(group)]
                group.append(self.cd.cb.decode_counters(line, 'RUSE', RUSE))
                require(group[-1]['sf'] == expected, f'expected RUSE SF{expected}')
                continue
            if line.startswith(b'GRID '):
                require(len(group) == len(SUBFRAMES), 'incomplete RUSE before GRID')
                grid_seen = True
            yield line


def audit_reuse(row, shadow=False):
    """Contrasta cada SF con SI antes de sumar los contadores de ambas rutas."""
    records = row['ruse']
    require(isinstance(records, list) and len(records) == len(SUBFRAMES), 'incomplete RUSE')
    attempts = row['si']['si_attempts']
    require(type(attempts) is int and 0 <= attempts < 2**32, 'invalid SI attempts')
    fallback = row['batch']['fallback']
    require(type(fallback) is int and fallback == 0, 'RUSE fallback')
    totals = Counter()
    for sf, record in zip(SUBFRAMES, records):
        where = f'RUSE SF{sf}'
        require(isinstance(record, dict) and set(record) == RUSE
                and all(type(v) is int and 0 <= v < 2**32 for v in record.values()),
                'invalid counters ' + where)
        require(record['sf'] == sf and record['shadow'] == int(shadow),
                'wrong order or mode ' + where)
        require(record['active'] == record['calls'] == attempts and not record['fail'],
                'incomplete coverage or error ' + where)
        for cfi in (2, 3):
            # Cada llamada activa exige al menos un REG del mapa en cada CFI.
            count = record[f'used{cfi}']
            require(count == record[f'want{cfi}'] and attempts <= count <= MAX_REGS * attempts,
                    f'invalid REG count CFI{cfi} ' + where)
        # La imagen activa no calcula referencias. Sin SI todos los totales son cero.
        bins = USED_BINS * attempts if shadow else 0
        llr = LLR_PER_REG * (record['used2'] + record['used3']) if shadow else 0
        require(record['bins'] == bins and not record['diff'], 'FFT mismatch ' + where)
        require(record['llr'] == llr and not record['bad'], 'LLR mismatch ' + where)
        totals.update({'ruse_' + key: record[key] for key in COUNTERS})
    return totals


def configure():
    """Mantiene las ocho asignaciones originales de PROBE."""
    probe_host.configure()


def validate(row, index):
    """Conserva la validacion de PROBE y comprueba la ruta activa."""
    stats = probe_host.validate(row, index)
    stats.update(audit_reuse(row))
    return stats


def report(path):
    """Incluye los reinicios fallidos en el denominador del informe."""
    return smooth_host.report(path, probe_host, validate)


def main(args):
    """Usa el mismo esquema al recoger y al revisar un archivo."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, ReuseRecords, validate, report)
    sys.exit('reuse_host.py PORT IMAGE OUT.json | reuse_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
