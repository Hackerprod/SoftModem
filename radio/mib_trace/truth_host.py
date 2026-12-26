# SPDX-License-Identifier: AGPL-3.0-or-later
"""Lee TR1 y coteja los contadores de signos con las dos rondas de Y1."""
import base64
import binascii
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zlib

import balance_host
import balance_metrics
import follow_host
import hold_host
import quality_host
import reuse_host
import scratch_host
import span_wire
from margin_host import require
from scratch_host import CALIBRATION, INVERSE, ORDER, SLOTS, configure

IMAGE = Path(__file__).with_name('truth.bin')
PAIRS = (SLOTS - CALIBRATION) // 2
PER_PACKET = 4
GROUPS = PAIRS // PER_PACKET
VERSIONS = (1, 129)
MISSING = [65535] * 3
PACKET = struct.Struct('<BB12HI')
TEXT_SIZE = 4 * ((PACKET.size + 2) // 3)
END_FIELDS = ('count', 'err', 'calls', 'cycles', 'peak', 'self')
END = re.compile(b'TR1END' + b''.join(
    b' ' + key.encode('ascii') + rb'=(0|[1-9][0-9]*)' for key in END_FIELDS))


class Rounds:
    """Solo conserva paquetes canonicos en su posicion exacta de cada ronda."""

    def __init__(self):
        self.packets = []
        self.pairs = []

    def add(self, encoded):
        """Exige el CRC antes de usar los indices y nunca rellena huecos."""
        turn, group = divmod(len(self.packets), GROUPS)
        require(turn < len(VERSIONS) and len(encoded) == TEXT_SIZE, 'cantidad o longitud TR1 invalida')
        try:
            raw = base64.b64decode(encoded, validate=True)
        except binascii.Error:
            raise ValueError('base64 TR1 invalido') from None
        require(len(raw) == PACKET.size and base64.b64encode(raw) == encoded,
                'base64 TR1 no canonico')
        version, index, *values, crc = PACKET.unpack(raw)
        require(zlib.crc32(raw[:-4]) == crc, 'CRC TR1 incorrecto')
        require((version, index) == (VERSIONS[turn], group), 'orden o version TR1 incorrectos')
        triples = [values[i:i+3] for i in range(0, len(values), 3)]
        if turn:
            start = group * PER_PACKET
            require(triples == self.pairs[start:start + PER_PACKET], 'copias TR1 distintas')
        else:
            require(all(t == MISSING or max(t[0], t[2]) + t[1] <= quality_host.PAYLOAD_BITS - 24
                        for t in triples), 'triple TR1 imposible')
            self.pairs.extend(triples)
        self.packets.append(encoded.decode('ascii'))

    def finish(self, fields):
        """Comprueba el cierre incluso sin barrido o sin referencias utilizables."""
        require(all(type(v) is int and 0 <= v < 2**(64 if k == 'cycles' else 32)
                    for k, v in fields.items()), 'contadores TR1END invalidos')
        count = fields['count']
        require(count in (0, PAIRS) and len(self.pairs) == count
                and len(self.packets) * PER_PACKET == count * len(VERSIONS),
                'rondas TR1 incompletas o inesperadas')
        require(fields['err'] == 0 and fields['self'] == 1, 'fallo interno o autoprueba TR1')
        calls, cycles, peak = (fields[k] for k in ('calls', 'cycles', 'peak'))
        require(calls == count - self.pairs.count(MISSING), 'mediciones TR1 incorrectas')
        # Cada llamada mide un entero positivo y una de ellas alcanza el maximo.
        if calls:
            require(peak > 0 and peak + calls - 1 <= cycles <= peak * calls, 'costes TR1 imposibles')
        else:
            require(cycles == peak == 0, 'costes TR1 sin mediciones')
        return dict(packets=self.packets, pairs=self.pairs, **fields)


class Reader(scratch_host.Reader):
    """Intercala TR1 antes de Y1 sin alterar el lector de SCRATCH."""

    def records(self, stream, start):
        """Rechaza intercalaciones y exige TR1END tambien si Y1END indica cero."""
        rounds = Rounds()
        transport = self.sweep.transport
        for line in super().records(stream, start):
            y1 = transport['packets'] or transport['damaged'] or transport['count'] is not None
            if line.lstrip().startswith(b'TR1'):
                require(not y1 and 'truth' not in self.row, 'TR1 fuera de orden o duplicado')
                if line.startswith(b'TR1 '):
                    rounds.add(line[4:])
                else:
                    match = END.fullmatch(line)
                    require(match is not None, 'formato TR1END invalido')
                    fields = dict(zip(END_FIELDS, map(int, match.groups()), strict=True))
                    self.row['truth'] = rounds.finish(fields)
                continue
            require('truth' in self.row or not (rounds.packets or y1), 'se esperaba TR1 o TR1END')
            if transport['count'] is not None:
                require(bool(self.row['truth']['count']) == bool(transport['count']),
                        'barridos TR1 e Y1 distintos')
            yield line


class TruthRecords(reuse_host.ReuseRecords):
    """El observador de BALANCE se limita a los contadores de cada reinicio."""

    def __init__(self, cd, row):
        super().__init__(Reader(balance_host.ObservedSource(cd, row), row, SLOTS), row)


def check_pair(row, number, triple):
    """La segunda solo aporta referencia si uso realmente la primera sin CRC."""
    i = CALIBRATION + 2 * number
    ph, joins, quality = (row[key] for key in ('ph', 'join', 'qual'))
    for pos in (i, i + 1):
        phase = 2 * (row['mode'] - 2) + 4 * (pos % 2)
        hold_host.validate_join(ph, joins, pos, phase)
        quality_host.validate_quality(quality[pos], ph[pos])
        require(ph[pos]['grant'] == joins[pos]['trust'] and not quality[pos]['invalid'],
                f'asignacion TR1 invalida en {pos}')
    first, second = joins[i], joins[i + 1]
    k = quality[i]['k']
    if second['used']:
        # JOIN comprueba tambien fase, RV, confianza, paso y tiempo positivo.
        require(second['trust'] and quality[i + 1]['k'] == k, f'suma TR1 incompatible en {i}')
    reference = first['accepted'] or (second['used'] and second['accepted'])
    require((triple != MISSING) == bool(reference), f'presencia TR1 incorrecta en {i}')
    if reference:
        err, zero, rot = triple
        require(max(err, rot) + zero <= k - 24, f'cuentas TR1 fuera de carga en {i}')


def check_truth(row, stats):
    """Reproduce ambas copias y coteja las parejas con los registros Y1 verificados."""
    require(not stats['y1_missing'] and not stats['y1_damaged']
            and stats['y1_packets'] == 2 * len(row['ph']), 'rondas Y1 incompletas')
    saved = row.get('truth')
    require(isinstance(saved, dict) and set(saved) == {'packets', 'pairs', *END_FIELDS}
            and isinstance(saved['packets'], list) and isinstance(saved['pairs'], list),
            'esquema TR1 incorrecto')
    rounds = Rounds()
    for text in saved['packets']:
        require(type(text) is str and text.isascii(), 'texto TR1 invalido')
        rounds.add(text.encode('ascii'))
    rebuilt = rounds.finish({k: saved[k] for k in END_FIELDS})
    require(saved['pairs'] == rebuilt['pairs']
            and all(type(v) is int for t in saved['pairs'] for v in t), 'reconstruccion TR1 incorrecta')
    require(saved['count'] == (PAIRS if row['ph'] else 0), 'longitud TR1 incompatible con Y1')
    for number, triple in enumerate(rebuilt['pairs']):
        check_pair(row, number, triple)
    return Counter(tr1_packets=len(rounds.packets), tr1_pairs=saved['count'],
                   tr1_calls=saved['calls'], tr1_cycles=saved['cycles'], tr1_peak=saved['peak'])


def audit_truth(row):
    """Ofrece a las metricas una comprobacion de TR1 contra los paquetes Y1 guardados."""
    return check_truth(row, span_wire.audit_transport(row, SLOTS))


def validate(row, index):
    """Valida el registro sin exigir una adquisicion para conservar los fallos."""
    obs = row.get('observer')
    require(isinstance(obs, dict) and set(obs) == set(balance_metrics.OBSERVER)
            and all(type(v) is int and v == 0 for v in obs.values()), 'observador TR1 invalido')
    stats = scratch_host.validate(row, index)
    stats.update(check_truth(row, stats))
    return stats


def check_image(digest):
    """La huella del archivo o del candidato debe coincidir con la imagen local."""
    require(type(digest) is str and digest.lower() == hashlib.sha256(IMAGE.read_bytes()).hexdigest(),
            'SHA256 de TRUTH incorrecto')


def report(path):
    """Mantiene los vetos de BALANCE y separa cobertura de la meta de tiempo."""
    data = json.loads(Path(path).read_text(encoding='utf8'), object_pairs_hook=balance_metrics.unique_fields)
    check_image(data['sha256'])
    rows = data['sessions']
    require(data['order'] == ORDER and isinstance(rows, list) and len(rows) <= len(ORDER),
            'serie TRUTH incorrecta')
    total, ticks = Counter(), []
    valid = peak = 0
    for index in range(len(ORDER)):
        try:
            require(index < len(rows), 'sin iniciar')
            row = rows[index]
            coverage, times = balance_metrics.validate(row, index)
            costs = audit_truth(row)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError, OverflowError) as exc:
            print('sesion', index + 1, 'FAIL', exc)
            continue
        valid += 1
        print('sesion', index + 1, dict(coverage), dict(costs), balance_metrics.timing(times))
        peak = max(peak, costs.pop('tr1_peak'))
        total.update(coverage)
        total.update(costs)
        ticks.extend(times)
    total['tr1_peak'] = peak
    print('sesiones validadas', valid, '/', len(ORDER), dict(total), balance_metrics.timing(ticks))
    return int(valid != len(ORDER))


def main(args):
    """Comprueba la imagen antes de iniciar el lector y conserva el orden original."""
    configure()
    if len(args) == 1:
        return report(args[0])
    if len(args) == 3:
        check_image(hashlib.sha256(Path(args[1]).read_bytes()).hexdigest())
        return follow_host.run(*args, TruthRecords, validate, report)
    sys.exit('truth_host.py PORT IMAGE OUT.json | truth_host.py OUT.json')


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
