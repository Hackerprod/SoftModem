# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita las renovaciones de pilotos y la cola de simbolos de SI publica."""
from collections import Counter
import sys

import epoch_wire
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
EPOCH = {'i', *epoch_wire.EPOCH_FLAGS, *epoch_wire.EPOCH_VALUES}
METRICS = epoch_wire.EPOCH_METRICS
COUNTS = epoch_wire.EPOCH_COUNTS


class EpochRecords(reuse_host.ReuseRecords):
    """Limita el transporte al plan de la sesion antes de recibir el primer paquete."""

    slots = SLOTS

    def __init__(self, cd, row):
        super().__init__(epoch_wire.Reader(cd, row, self.slots), row)


def assignment(i, mode, inv, continuous=False):
    """Fija las dos paridades por pareja aun si la primera captura no aporta datos."""
    if i < CALIBRATION:
        return 0, 0, 0
    g, k = divmod((i - CALIBRATION) // 2, 4)
    b = 1 if continuous else (0, 1, 1, 0)[k] ^ inv
    parity = (k >> 1) ^ (g & 1) ^ (mode - 2)
    parity11 = (k & 1) ^ ((g >> 1) & 1) ^ (mode - 2)
    return b, parity, parity11


def audit_epoch(row, continuous=False):
    """Valida cada medida tras calibrar incluso si el CRC de SI ha fallado."""
    records = row['epoch']
    require(isinstance(records, list) and len(records) == len(row['ph']), 'incomplete EPOCH')
    totals = Counter(epoch_grants=0, epoch_applied=0)
    totals.update({'epoch_' + key: 0 for key in COUNTS})
    for i, z in enumerate(records):
        require(isinstance(z, dict) and set(z) == EPOCH and z['i'] == i
                and all(type(v) is int and 0 <= v < 2**16 for v in z.values()),
                f'invalid EPOCH schema or order at {i}')
        if i < CALIBRATION:
            require(not any(z[k] for k in EPOCH - {'i'}), f'nonzero EPOCH calibration at {i}')
            continue
        b, parity, parity11 = assignment(i, row['mode'], row['inv'], continuous)
        require((z['b'], z['parity'], z['parity11']) == (b, parity, parity11),
                f'wrong EPOCH assignment at {i}')
        if not row['ph'][i]['grant']:
            require(not any(z[k] for k in EPOCH - {'i', 'b', 'parity', 'parity11'}),
                    f'EPOCH without grant at {i}')
            continue

        require(z['done'] == 1 and not z['err'] and z['applied'] == b,
                f'EPOCH incomplete measurement or wrong method at {i}')
        require(all(z[k] <= 10000 for k in METRICS), f'invalid EPOCH quality at {i}')
        q = row['qual'][i]
        # En s8 y s11 hay el mismo numero de ajustes y reservas a cada lado de DC.
        n4, n8, n23 = late_host.pilot_counts(q['rb'], q['nr'])
        require(n4 and n8 and n23 and (z['n4'], z['n8'], z['n23'], z['n11'], z['nheld11'])
                == (n4, n8, n23, n8, n23), f'invalid EPOCH pilot counts at {i}')
        # Las tres rutas comparten el inicio y el final de la cola incluidos los ceros.
        start = q['n0'] + 80 * q['nr']
        tail = 16 * z['tail16']
        require(tail == 64 * q['nr'] and start + tail == q['n0'] + q['n1'],
                f'invalid EPOCH tail at {i}')
        totals.update(epoch_grants=1, epoch_applied=z['applied'])
        totals.update({'epoch_' + key: z[key] for key in COUNTS})
    return totals


def audit(row, index, plan, continuous):
    """QUAL conserva A y SMT mide B siempre que existe asignacion tras calibrar."""
    stats = epoch_wire.audit_transport(row, plan.SLOTS)
    stats.update(power_host.audit_tracking(row, index, plan))
    stats.update(smooth_host.audit_smooth(row, continuous=True))
    stats.update(probe_host.audit_probe(row))
    stats.update(reuse_host.audit_reuse(row))
    stats.update(audit_epoch(row, continuous))
    return stats


def configure():
    """Usa el orden y las inversiones de los ocho reinicios de REUSE."""
    reuse_host.configure()


def validate(row, index):
    """Exige ABBA por pareja sin alterar el seguimiento comun ni las paridades."""
    return audit(row, index, reuse_host, continuous=False)


def report(path):
    """Incluye los reinicios fallidos y los que no llegaron a empezar."""
    return smooth_host.report(path, reuse_host, validate)


def main(args):
    """Comparte el validador entre la recogida sin reintentos y la revision offline."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, EpochRecords, validate, report)
    sys.exit('epoch_host.py PORT IMAGE OUT.json | epoch_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
