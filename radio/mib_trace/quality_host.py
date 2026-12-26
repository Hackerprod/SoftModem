# SPDX-License-Identifier: AGPL-3.0-or-later
"""Collect public SI quality counters and audit them with the CROSSMIX checks."""
import sys

import crossmix_host
import pairsib_host
from margin_host import require

METRICS = ('d0', 'd1', 'f01', 'f23', 't01')
QUAL = {'i', 'rb', 'nr', 'cfi', 'k', 'n0', 'n1', 'angle', 'invalid', *METRICS}
GRID_PRBS = 50
PAYLOAD_BITS = 128 * 8


class QualityRecords(pairsib_host.JoinRecords):
    """Keep JOIN handling intact and consume only QUAL before the grid summary."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['qual'] = []
        self.limit = len(crossmix_host.schedule(row['mode']))

    def records(self, stream, start):
        """Preserve every measurement, including those marked invalid on board."""
        for line in super().records(stream, start):
            if line.startswith(b'QUAL '):
                require('grid' not in self.row and len(self.row['qual']) < self.limit,
                        'unexpected QUAL')
                self.row['qual'].append(self.cd.cb.decode_counters(line, 'QUAL', QUAL))
            else:
                yield line


def validate_quality(q, ph):
    """Check one integer record against its scheduled PH observation."""
    require(isinstance(q, dict) and set(q) == QUAL and all(type(v) is int for v in q.values())
            and q['i'] == ph['i'], 'invalid QUAL schema or order')
    require(q['invalid'] in (0, 1) and -3142 <= q['angle'] <= 3142
            and all(0 <= q[key] <= 10000 for key in METRICS), 'invalid QUAL range')
    if not ph['grant']:
        require(not any(q[key] for key in QUAL - {'i'}), 'QUAL without grant')
        return
    if not q['nr']:
        # A grant can fail before the demapper has any measurements.
        require(q['invalid'] and not any(q[key] for key in QUAL - {'i', 'invalid'}),
                'invalid QUAL missing grant measurements')
        return

    rb, nr, cfi, k = (q[key] for key in ('rb', 'nr', 'cfi', 'k'))
    require(0 <= rb < GRID_PRBS and 1 <= nr <= GRID_PRBS - rb and 1 <= cfi <= 3
            and 24 < k <= PAYLOAD_BITS and k % 8 == 0, 'invalid QUAL allocation')
    # SF5 has seven symbols per slot. CRS occupies four tones per PRB at
    # symbols 1 (when CFI=1), 4, 7, 8 and 11 for four ports. Symbols 5 and 6 also reserve the central six PRBs.
    center = max(0, min(rb + nr, 28) - max(rb, 22))
    max0 = 2 * (((7 - cfi) * 12 - 4 - 4 * (cfi == 1)) * nr - 2 * 12 * center)
    max1 = 2 * (7 * 12 - 3 * 4) * nr
    for key, limit in (('n0', max0), ('n1', max1)):
        require(0 <= q[key] <= limit and q[key] % 4 == 0
                and (q['invalid'] or q[key] == limit > 0), 'invalid QUAL bit count ' + key)


def validate(row, index):
    """Retain all crossover checks and require exactly one QUAL per PH."""
    crossmix_host.validate(row, index)
    require(isinstance(row['qual'], list) and len(row['qual']) == len(row['ph']),
            'incomplete QUAL')
    for q, ph in zip(row['qual'], row['ph']):
        validate_quality(q, ph)


def configure():
    """Bind the shared CLI validator without replacing the base validator."""
    crossmix_host.configure()
    pairsib_host.validate = validate


def main(args):
    """Reuse the original reset schedule and persistence for a dedicated run."""
    configure()
    if len(args) == 1:
        return pairsib_host.report(args[0])
    if len(args) == 3:
        original = pairsib_host.JoinRecords
        pairsib_host.JoinRecords = QualityRecords
        try:
            return pairsib_host.run(*args)
        finally:
            pairsib_host.JoinRecords = original
    sys.exit('quality_host.py PORT IMAGE OUT.json | quality_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
