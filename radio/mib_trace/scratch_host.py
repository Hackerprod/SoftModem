# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lee la reserva temporal de SCRATCH y conserva todos los controles de SPAN."""
from collections import Counter
import re
import sys

import follow_host
import reuse_host
import span_host
import span_wire
from margin_host import require
from span_host import CALIBRATION, INVERSE, ORDER, SLOTS, configure

POOL_COUNTS = ('calls', 'got', 'freed', 'bytes', 'err', 'ready')
POOL_CYCLES = ('setup', 'close')
POOL_FIELDS = POOL_COUNTS + POOL_CYCLES
POOL_LINE = re.compile(b'POOL' + b''.join(
    b' ' + key.encode('ascii') + rb'=(0|[1-9][0-9]*)' for key in POOL_FIELDS))
# Cada tono complejo contiene dos componentes de 16 bits.
BLOCK_BYTES = reuse_host.USED_BINS * 2 * 2


class Reader(span_wire.Reader):
    """Exige una sola linea POOL entre Y1END y BANK incluso sin adquisicion."""

    def records(self, stream, start):
        """SPAN consume ambos delimitadores y conserva los errores de transporte."""
        seen_pool = False
        for line in super().records(stream, start):
            closed = self.sweep.transport['count'] is not None
            if line.lstrip().startswith(b'POOL'):
                require(closed and not seen_pool and 'bank' not in self.row,
                        'POOL fuera de orden o duplicado')
                match = POOL_LINE.fullmatch(line)
                require(match is not None, 'formato POOL invalido')
                self.row['pool'] = dict(zip(POOL_FIELDS, map(int, match.groups()), strict=True))
                seen_pool = True
                continue
            if closed:
                require(seen_pool and 'bank' in self.row, 'se esperaba Y1END POOL BANK RUSE')
            yield line


class ScratchRecords(reuse_host.ReuseRecords):
    """Entrega los sondeos y ambas filas RUSE a los lectores originales."""

    slots = SLOTS

    def __init__(self, cd, row):
        super().__init__(Reader(cd, row, self.slots), row)


def audit_pool(row):
    """Mantiene los contadores de reservas parciales y registra su fallo por separado."""
    pool = row['pool']
    require(isinstance(pool, dict) and set(pool) == set(POOL_FIELDS)
            and all(type(v) is int and 0 <= v < 2**(64 if k in POOL_CYCLES else 32)
                    for k, v in pool.items()), 'contadores POOL invalidos')
    # El barrido ya entro en read_cfi aunque ninguna captura llegue a procesarse.
    if row['si']['si_pairs']:
        complete = (pool['calls'] == pool['ready'] == 1 and not pool['err']
                    and pool['got'] == pool['freed'] == span_host.SYMBOLS
                    and pool['bytes'] == BLOCK_BYTES and pool['setup'] > 0 and pool['close'] > 0)
    else:
        complete = not any(pool.values())
    totals = Counter({'pool_' + key: pool[key] for key in POOL_FIELDS})
    totals['pool_failures'] = int(not complete)
    return totals


def audit(row, index, plan):
    """Conserva el resultado de BANK aunque la reserva tambien haya fallado."""
    stats = plan.validate(row, index)
    stats.update(audit_pool(row))
    return stats


def validate(row, index):
    """Verifica el plan cruzado y sus tres bloques temporales."""
    return audit(row, index, span_host)


def report_series(path, plan, validator):
    """Suma el veto de POOL sin excluir sesiones ni alterar los vetos de SPAN."""
    failures = 0

    def inspect(row, index):
        nonlocal failures
        stats = validator(row, index)
        stats['veto_pool'] = stats['pool_failures']
        failures += stats['veto_pool']
        return stats

    invalid = span_host.report_series(path, plan, inspect)
    return int(invalid or failures > 0)


def report(path):
    """Revisa los ocho reinicios en su orden original."""
    return report_series(path, span_host, validate)


def main(args):
    """Comparte el lector y la persistencia con la serie activa de SPAN."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, ScratchRecords, validate, report)
    sys.exit('scratch_host.py PORT IMAGE OUT.json | scratch_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
