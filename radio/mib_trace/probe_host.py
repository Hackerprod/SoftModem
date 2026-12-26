# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita los dos bancos de sincronizacion publica antes del barrido SMOOTH."""
from collections import Counter
import math
import struct
import sys

import follow_host
import smooth_host
from margin_host import require

ORDER = smooth_host.ORDER
INVERSE = smooth_host.INVERSE
SLOTS = smooth_host.SLOTS
CALIBRATION = smooth_host.CALIBRATION
FLAGS = {'ok', 'hit', 'same', 'half', 'norm', 'strong', 'err'}
SCORES = {'peak', 'alt', 'sss', 'second'}
PLANNED = {'i', 'sf', 'phase', 'step', 'ticks'}
PROBE = PLANNED | FLAGS | SCORES | {'dt', 'n', 'lag'}
PHASES = (0, 20)
AGES = ('age_ms', 'probe2_ms')
ROWS = len(AGES) * len(PHASES)

# Constantes de esp_sdr.h, cell_search.h y real_cell en la imagen de prueba.
RAW_SAMPLES = 16380
DECIMATION = 40
PSS_LENGTH = 67
CPU_MHZ = 240
CYCLES_MS = CPU_MHZ * 1000
PROBE_OFFSET = 104000 - 150 * CPU_MHZ
INITIAL_PPB = -9100
MAX_FIT_PPB = 30000
SCALE = 1000000


class ProbeRecords(smooth_host.SmoothRecords):
    """Separa PROBE y deja los grupos de SI y eventos al lector existente."""

    def __init__(self, cd, row):
        super().__init__(cd, row)
        row['probe'] = []

    def records(self, stream, start):
        """Conserva solo los contadores declarados antes de GRID."""
        grid_seen = 'grid' in self.row
        for line in super().records(stream, start):
            if line.startswith(b'PROBE'):
                group = self.row['probe']
                require(not grid_seen and len(group) < ROWS, 'unexpected PROBE')
                group.append(self.cd.cb.decode_counters(line, 'PROBE', PROBE))
            else:
                if line.startswith(b'GRID '):
                    grid_seen = True
                yield line


def float32(value):
    """Reproduce la precision de las comparaciones del receptor."""
    return struct.unpack('>f', struct.pack('>f', value))[0]


def score_bounds(score):
    """Acota los float positivos compatibles con lround de una millonesima."""
    def first_bits(q):
        # Para valores no negativos los bits conservan el orden del float.
        edge = max(0.0, (q - 0.5) / SCALE)
        packed = struct.pack('>f', edge)
        return struct.unpack('>I', packed)[0] + (struct.unpack('>f', packed)[0] < edge)

    def from_bits(bits):
        return struct.unpack('>f', struct.pack('>I', bits))[0]

    return from_bits(first_bits(score)), min(1.0, from_bits(first_bits(score + 1) - 1))


def audit_scores(p, index):
    """Comprueba los flags sin inferir identidad ni rechazar controles positivos."""
    require(all(0 <= p[k] <= SCALE for k in SCORES) and p['second'] <= p['sss'],
            f'invalid PROBE scores at {index}')
    low, high = score_bounds(p['peak'])
    require((low >= 0.25) <= p['hit'] <= (high >= 0.25), f'wrong PROBE hit at {index}')

    # sss_detect redondea el menor adelanto de 71.354 muestras al entero mas cercano.
    if p['lag'] < 71:
        require(not any(p[k] for k in ('sss', 'second', 'norm', 'same', 'half', 'strong')),
                f'PROBE SSS outside bank at {index}')
    first_min, first_max = score_bounds(p['sss'])
    second_min, second_max = score_bounds(p['second'])

    def strong(first, second):
        return p['norm'] and first >= float32(0.4) and first >= float32(float32(1.8) * second)

    require(strong(first_min, second_max) <= p['strong'] <= strong(first_max, second_min),
            f'wrong PROBE strong at {index}')


def audit_ages(banks, mib):
    """Exige una misma pendiente para ambas edades incluso con consenso sin ppb publicado."""
    def age(step, ppb):
        # projected_at redondea ciclos antes de truncar los milisegundos.
        period = 5 * CYCLES_MS * (1.0 + ppb * 1e-9)
        return (PROBE_OFFSET + math.floor(step * period + 0.5)) // CYCLES_MS

    require(banks[0]['step'] < banks[1]['step'], 'unordered PROBE banks')
    lower, upper = (-MAX_FIT_PPB, MAX_FIT_PPB) if mib['consensus'] else (INITIAL_PPB, INITIAL_PPB)
    # La edad crece con la pendiente. Buscar el minimo comun y verificar ambas al final.
    for bank, key in zip(banks, AGES):
        hi = upper
        while lower < hi:
            mid = (lower + hi) // 2
            if age(bank['step'], mid) < mib[key]:
                lower = mid + 1
            else:
                hi = mid
    require(all(age(bank['step'], lower) == mib[key] for bank, key in zip(banks, AGES)),
            'PROBE ages mismatch')


def audit_probe(row):
    """Reconstruye la puerta original con fase cero y cuenta cada banco una vez."""
    probes, mib = row['probe'], row['mib']
    signals = ('direct', 'anchor', 'matches', 'hypothesis', 'consensus')
    counts = AGES + ('probes40', 'hits40')
    require(type(row['grid']['mhz']) is int and row['grid']['mhz'] == CPU_MHZ,
            'wrong PROBE clock')
    require(all(type(mib[k]) is int and mib[k] in (0, 1) for k in signals)
            and mib['consensus'] <= mib['anchor']
            and mib['matches'] == mib['direct'] + mib['anchor']
            and mib['matches'] + mib['hypothesis'] <= 1, 'invalid PROBE source')
    require(all(type(mib[k]) is int and 0 <= mib[k] < 2**32 for k in counts),
            'invalid PROBE counters')
    candidate = mib['matches'] or mib['hypothesis']
    require(isinstance(probes, list) and len(probes) == ROWS * candidate, 'incomplete PROBE')
    if not candidate:
        require(not any(mib[k] for k in counts) and not row['ph'], 'PROBE without candidate')
        return Counter(probe_rows=0)

    first = row['inv'] ^ int(row['mode'] == 3)
    banks = probes[::len(PHASES)]
    for index, p in enumerate(probes):
        i, offset = divmod(index, len(PHASES))
        require(isinstance(p, dict) and set(p) == PROBE and all(type(v) is int for v in p.values()),
                f'invalid PROBE schema at {index}')
        require(p['i'] == i and p['phase'] == PHASES[offset] and p['sf'] == 5 * (first ^ i)
                and 0 <= p['step'] < 2**64 and p['step'] % 2 == (first ^ i),
                f'wrong PROBE order or parity at {index}')
        require(all(p[k] in (0, 1) for k in FLAGS) and -(2**31) <= p['dt'] < 2**31
                and 0 < p['ticks'] < 2**32 and p['ticks'] == probes[0]['ticks'],
                f'invalid PROBE flags or timing at {index}')
        require(all(p[k] == banks[i][k] for k in ('step', 'ok', 'dt')),
                f'PROBE bank mismatch at {index}')
        if not p['ok']:
            require(not any(p[k] for k in PROBE - PLANNED), f'nonempty failed PROBE at {index}')
            continue
        # CIC2 consume dos ventanas menos una muestra y avanza una ventana completa.
        taps = 2 * DECIMATION - 1
        samples = 1 + (RAW_SAMPLES - p['phase'] - taps) // DECIMATION
        require(p['n'] == samples and 0 <= p['lag'] <= samples - PSS_LENGTH,
                f'invalid PROBE samples or lag at {index}')
        audit_scores(p, index)

    audit_ages(banks, mib)
    require(sum(p['ok'] for p in banks) == mib['probes40']
            and sum(p['hit'] for p in banks) == mib['hits40'], 'PROBE MIB totals mismatch')
    require(not row['ph'] or mib['hits40'], 'SI without original PROBE hit')
    return Counter(probe_rows=len(probes), probes40=mib['probes40'], hits40=mib['hits40'],
                   probe_errors=sum(p['err'] for p in probes))


def configure():
    """Comparte el calendario y las inversiones de SMOOTH."""
    smooth_host.configure()


def validate(row, index):
    """Mantiene la auditoria completa de SMOOTH y verifica los dos intentos."""
    stats = smooth_host.validate(row, index)
    stats.update(audit_probe(row))
    return stats


def report(path):
    """Incluye los ocho reinicios aunque no se llegue a SI."""
    return smooth_host.report(path, smooth_host, validate)


def main(args):
    """Usa el mismo lector en adquisicion y en auditoria de un archivo."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        return follow_host.run(*args, ProbeRecords, validate, report)
    sys.exit('probe_host.py PORT IMAGE OUT.json | probe_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
