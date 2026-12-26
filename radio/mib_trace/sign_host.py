# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita las mediciones pareadas de signos y dispersion sobre SI publica."""
from collections import Counter
import sys

import follow_host
import late_host
import power_host
import probe_host
import reuse_host
import sign_wire
import smooth_host
from margin_host import require

ORDER = reuse_host.ORDER
INVERSE = reuse_host.INVERSE
SLOTS = reuse_host.SLOTS
CALIBRATION = reuse_host.CALIBRATION
SIGN = {'i', *sign_wire.SIGN_FLAGS, *sign_wire.SIGN_VALUES}
METRICS = ('t23a', 't23b', 'd8a', 'd8b', 'dra', 'drb')
COUNTS = ('n4', 'n8', 'n23', 'n', 'z', 'both', 'add', 'fix')


class SignRecords(reuse_host.ReuseRecords):
    """Entrega los informes agregados al lector previo tras separar los paquetes S1."""

    def __init__(self, cd, row):
        super().__init__(sign_wire.Reader(cd, row), row)


def assignment(i, mode, inv):
    """Cada hueco ocupa su turno sin alterar el metodo ni la paridad de la pareja."""
    if i < CALIBRATION:
        return 0, 0
    block, position = divmod((i - CALIBRATION) // 2, 4)
    b = (0, 1, 1, 0)[position] ^ inv
    parity = (position >> 1) ^ (block & 1) ^ (mode - 2)
    return b, parity


def audit_sign(row):
    """Valida ambos metodos en cada grant aun si la decodificacion falla."""
    records = row['sign']
    require(isinstance(records, list) and len(records) == len(row['ph']), 'incomplete SIGN')
    totals = Counter(sign_grants=0, sign_applied=0)
    totals.update({'sign_' + key: 0 for key in COUNTS})
    for i, z in enumerate(records):
        require(isinstance(z, dict) and set(z) == SIGN and z['i'] == i
                and all(type(v) is int and 0 <= v < 2**16 for v in z.values()),
                f'invalid SIGN schema or order at {i}')
        if i < CALIBRATION:
            require(not any(z[k] for k in SIGN - {'i'}), f'nonzero SIGN calibration at {i}')
            continue
        b, parity = assignment(i, row['mode'], row['inv'])
        require(z['b'] == b and z['parity'] == parity, f'wrong SIGN assignment at {i}')
        if not row['ph'][i]['grant']:
            require(not any(z[k] for k in SIGN - {'i', 'b', 'parity'}),
                    f'SIGN without grant at {i}')
            continue

        require(z['done'] == 1 and not z['err'] and z['applied'] == b,
                f'SIGN incomplete measurement or wrong method at {i}')
        require(all(z[k] <= 10000 for k in METRICS), f'invalid SIGN quality at {i}')
        q = row['qual'][i]
        require(q['d0'] == row['smt'][i]['d0'], f'SIGN D0 disagreement at {i}')
        pilots = late_host.pilot_counts(q['rb'], q['nr'])
        require(all(pilots) and tuple(z[k] for k in late_host.COUNTS) == pilots,
                f'invalid SIGN pilot counts at {i}')

        # Las primeras visitas terminan antes de todas las repeticiones.
        # El simbolo 8 empieza despues de las primeras copias que se comparan.
        distinct = 3 * (q['k'] + 4)
        repeats = q['n0'] + q['n1'] - distinct
        boundary = q['n0'] + 16 * q['nr']
        require(0 < repeats <= boundary <= distinct and z['n'] == repeats,
                f'invalid SIGN repetition geometry at {i}')
        usable = repeats - z['z']
        require(usable > 0 and z['both'] + z['add'] + z['fix'] <= usable,
                f'invalid SIGN disagreement counts at {i}')
        totals.update(sign_grants=1, sign_applied=z['applied'])
        totals.update({'sign_' + key: z[key] for key in COUNTS})
    return totals


def configure():
    """Mantiene las ocho asignaciones e inversiones del calendario REUSE."""
    reuse_host.configure()


def validate(row, index):
    """Contrasta el transporte con los grupos antes de auditar los controles originales."""
    stats = sign_wire.audit_transport(row)
    stats.update(power_host.audit_tracking(row, index, reuse_host))
    stats.update(smooth_host.audit_smooth(row, continuous=True))
    stats.update(probe_host.audit_probe(row))
    stats.update(reuse_host.audit_reuse(row))
    stats.update(audit_sign(row))
    return stats


def report(path):
    """Conserva en el informe todos los reinicios del plan incluidos los incompletos."""
    return smooth_host.report(path, reuse_host, validate)


def main(args):
    """Utiliza el mismo validador para la recogida y para el archivo guardado."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, SignRecords, validate, report)
    sys.exit('sign_host.py PORT IMAGE OUT.json | sign_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
