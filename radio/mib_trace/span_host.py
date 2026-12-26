# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita los pilotos reservados y las dos mascaras de SI publica de SPAN."""
from collections import Counter
import sys

import follow_host
import late_host
import power_host
import probe_host
import reuse_host
import smooth_host
import span_wire
from margin_host import require
from quality_host import GRID_PRBS
from si_integrity import issues

ORDER = reuse_host.ORDER
INVERSE = reuse_host.INVERSE
SLOTS = reuse_host.SLOTS
CALIBRATION = reuse_host.CALIBRATION
SPAN = {'i', *span_wire.SPAN_FLAGS, *span_wire.SPAN_VALUES}
METRICS = tuple(key for key in span_wire.SPAN_WORDS if key != 'edge')
COUNTS = ('edge',) + span_wire.SPAN_COUNTS
SYMBOLS = 3
BANK = set(span_wire.BANK_FIELDS)


class SpanRecords(reuse_host.ReuseRecords):
    """Mantiene PROBE y RUSE e intercala las dos rondas de contadores Y1."""

    slots = SLOTS

    def __init__(self, cd, row):
        super().__init__(span_wire.Reader(cd, row, self.slots), row)


def assignment(i, mode, inv, continuous=False):
    """Fija el brazo y la paridad de s8 antes de saber si hubo asignacion."""
    if i < CALIBRATION:
        return 0, 0
    g, k = divmod((i - CALIBRATION) // 2, 4)
    b = 1 if continuous else (0, 1, 1, 0)[k] ^ inv
    parity = (k >> 1) ^ (g & 1) ^ (mode - 2)
    return b, parity


def audit_span(row, continuous=False):
    """Comprueba el contraste sobre la misma cola incluso con CRC negativo."""
    records = row['span']
    require(isinstance(records, list) and len(records) == len(row['ph']), 'SPAN incompleto')
    totals = Counter(span_grants=0, span_applied=0)
    totals.update({'span_' + key: 0 for key in COUNTS})
    for i, z in enumerate(records):
        require(isinstance(z, dict) and set(z) == SPAN and z['i'] == i
                and all(type(v) is int and 0 <= v < 2**16 for v in z.values()),
                f'esquema u orden SPAN invalido en {i}')
        if i < CALIBRATION:
            require(not any(z[k] for k in SPAN - {'i'}), f'SPAN durante calibracion en {i}')
            continue

        b, parity = assignment(i, row['mode'], row['inv'], continuous)
        require((z['b'], z['parity']) == (b, parity), f'plan SPAN incorrecto en {i}')
        if not row['ph'][i]['grant']:
            require(not any(z[k] for k in SPAN - {'i', 'b', 'parity'}),
                    f'SPAN sin asignacion en {i}')
            continue

        require(z['done'] == 1 and not z['err'] and z['applied'] == b,
                f'medida o aplicacion SPAN incompleta en {i}')
        require(all(z[k] <= 10000 for k in METRICS), f'calidad SPAN invalida en {i}')
        q = row['qual'][i]
        rb, nr = q['rb'], q['nr']
        pilots = late_host.pilot_counts(rb, nr)
        require(all(pilots) and (z['n4'], z['n8'], z['n23']) == pilots,
                f'pilotos SPAN incorrectos en {i}')
        # Cada segmento aporta dos extremos. Tocar DC sin cruzarlo no divide el tramo.
        segments = 1 + (rb < GRID_PRBS // 2 < rb + nr)
        require(z['edge'] == 2 * segments and z['held11'] == 4 * nr and not z['updates11'],
                f'reserva SPAN de s11 incorrecta en {i}')
        start = q['n0'] + 80 * nr
        tail = 16 * z['tail16']
        require(tail == 64 * nr and start + tail == q['n0'] + q['n1'],
                f'cola SPAN incorrecta en {i}')
        totals.update(span_grants=1, span_applied=z['applied'])
        totals.update({'span_' + key: z[key] for key in COUNTS})
    return totals


def audit_bank(row, shadow=False):
    """Cuenta las incidencias sin perder las otras mediciones de un reinicio."""
    bank = row['bank']
    require(isinstance(bank, dict) and set(bank) == BANK
            and all(type(v) is int and 0 <= v < 2**(64 if k in span_wire.BANK_CYCLES else 32)
                    for k, v in bank.items()), 'contadores BANK invalidos')
    require(bank['shadow'] == int(shadow), 'modo BANK incorrecto')
    n = row['si']['si_attempts']
    require(type(n) is int and 0 <= n < 2**32, 'numero de inspecciones SI invalido')
    symbols = SYMBOLS * n
    compared = reuse_host.USED_BINS * symbols if shadow else 0
    # Sin inspecciones todos los acumulados deben ser cero, tambien en sombra.
    complete = (bank['n'] == bank['ok'] == bank['clear'] == n
                and bank['put'] == bank['get'] == symbols
                and bank['cmp'] == compared and not bank['err'] and not bank['bad']
                and bool(bank['orig']) == bool(n and shadow)
                and all(bool(bank[k]) == bool(n) for k in ('save', 'load', 'wipe')))
    totals = Counter({'bank_' + key: bank[key] for key in span_wire.BANK_COUNTS + span_wire.BANK_CYCLES})
    totals['bank_failures'] = int(not complete)
    return totals


def audit(row, index, plan, continuous, shadow=False):
    """Mantiene ambos RUSE activos incluso cuando BANK se mide en sombra."""
    stats = span_wire.audit_transport(row, plan.SLOTS)
    stats.update(power_host.audit_tracking(row, index, plan))
    stats.update(smooth_host.audit_smooth(row, continuous=True))
    stats.update(probe_host.audit_probe(row))
    stats.update(reuse_host.audit_reuse(row))
    stats.update(audit_span(row, continuous))
    stats.update(audit_bank(row, shadow))
    return stats


def configure():
    """Conserva el orden y las inversiones de los ocho reinicios cruzados."""
    reuse_host.configure()


def validate(row, index):
    """Exige el cruce por pareja y el banco activo."""
    return audit(row, index, reuse_host, continuous=False)


def report_series(path, plan, validator):
    """Separa la integridad del registro de la cobertura y los vetos del ensayo."""
    vetoes = Counter()

    def inspect(row, index):
        stats = validator(row, index)
        # Una sesion sin adquisicion sigue en el denominador. No sustituir sus huecos.
        probes = row['probe']
        veto = dict(bank=stats['bank_failures'], si=int(bool(issues(row))),
                    y1=int(bool(stats['y1_missing'] or stats['y1_damaged'])),
                    coverage=int(row['si']['si_attempts'] != plan.SLOTS),
                    probe=int(len(probes) != probe_host.ROWS or any(
                        not p['ok'] or p['err'] or p['alt'] >= 250000
                        or (p['strong'] and not (p['same'] and p['half'])) for p in probes)))
        vetoes.update(veto)
        stats.update({'veto_' + key: value for key, value in veto.items()})
        return stats

    invalid = smooth_host.report(path, plan, inspect)
    return int(invalid or any(vetoes.values()))


def report(path):
    """Incluye las sesiones fallidas y los reinicios que no llegaron a comenzar."""
    return report_series(path, reuse_host, validate)


def main(args):
    """Usa el mismo lector al recoger y al auditar el archivo guardado."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, SpanRecords, validate, report)
    sys.exit('span_host.py PORT IMAGE OUT.json | span_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
