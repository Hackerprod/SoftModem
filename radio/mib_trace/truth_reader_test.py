# SPDX-License-Identifier: AGPL-3.0-or-later
"""Contrasta lectores y controles TR1 con registros sinteticos en memoria."""
import base64
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
from itertools import combinations, count
import json
from pathlib import Path
import struct
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

import balance_host
import balance_metrics
import balance_reader_test as base
import phase_host
import probe_host
import span_wire
import truth_host as host

ABSENT = (65535, 65535, 65535)
MEASURED = {0: (2, 2, 25), 1: (16, 4, 27), 43: (0, 56, 0)}
GRANTS = {8, 9, 10, 11, 13, 14, 15, 16, 17, 94}
ACCEPTED = {8, 9, 11, 13, 15, 94}
END = b'TR1END count=44 err=0 calls=3 cycles=198 peak=78 self=1'
EMPTY = b'TR1END count=0 err=0 calls=0 cycles=0 peak=0 self=1'


def packet(tag, body, corrupt=False):
    """Calcula el CRC independientemente de la logica de lectura."""
    checksum = struct.pack('<I', zlib.crc32(body) ^ int(corrupt))
    return tag + b' ' + base64.b64encode(body + checksum)


def tr1(version, group, values=MEASURED, corrupt=False):
    """Cuatro parejas por linea con indices implicitos tras la calibracion."""
    body = bytes((version, group)) + b''.join(
        struct.pack('<HHH', *values.get(i, ABSENT)) for i in range(group * 4, group * 4 + 4))
    return packet(b'TR1', body, corrupt)


def rounds(values=MEASURED):
    """Devuelve las dos rondas completas sin incluir el cierre."""
    return [tr1(v, g, values) for v in (1, 129) for g in range(11)]


def y1(index, turn, i):
    """Incluye directa doble, rescate, segunda sola, suma fallida y signos nulos."""
    arm = index % 2
    phase = 2 * arm + 4 * (i % 2)
    grant, success = int(i in GRANTS), int(i in ACCEPTED)
    active = int(i >= 8)
    ph = arm | 14 | (grant << 4) | (success * 96)
    join = 1 | (2 * (i in (11, 17))) | (grant << 2) | (success << 3) | (active << 4)
    dt = 9600000 + (i == 95) if i else 0
    fields = [(3, 131)[turn], i, ph, 2 if i else 0, phase, (0, 2, 3, 1)[phase // 2], 0, 0, dt, join]
    # Las segundas sin suma pueden cambiar de K. Todas las primeras usan 56 bits utiles.
    fields.extend([1, 2, 2, 88 if i in (9, 15) else 80, 224, 288] + [0] * 7 if grant else [0] * 13)
    fields.extend([0, 0, 0])
    fields.extend([active, grant, 0, 224 * grant, 288 * grant, 0, 0, 0, 8 * grant, 0])
    b = parity = 0
    if active:
        g, k = divmod((i - 8) // 2, 4)
        b = (0, 1, 1, 0)[k] ^ int(2 <= index <= 5)
        parity = (k >> 1) ^ (g & 1) ^ arm
    flags = b | (b * grant << 1) | (parity << 2) | (grant << 4)
    fields.extend([0, 0, 0, 0, 0, 2 * grant, 0, flags])
    fields.extend([6, 4, 2, 0, 8, 8] if grant else [0] * 6)
    return packet(b'Y1', span_wire.BODY.pack(*fields))


def session(index, extra):
    """Genera un barrido sin muestras ni mensajes para ambos sentidos del plan."""
    empty = list(base.empty_session(base.mask()))
    yield from empty[:3]
    first = int(2 <= index <= 5) ^ (index % 2)
    for i in (0, 1):
        for phase in (0, 20):
            yield base.line('PROBE', probe_host.PROBE, i=i, sf=5 * (first ^ i), phase=phase,
                            step=2 * (i + 1) + (first ^ i), ok=1, ticks=1, peak=500000, hit=1, n=408)
    yield from extra
    for turn in (0, 1):
        for i in range(96):
            yield y1(index, turn, i)
    grants, passed = len(GRANTS), len(ACCEPTED)
    failed = grants - passed
    values = {
        'Y1END': dict(count=96),
        'POOL': dict(calls=1, got=3, freed=3, bytes=2400, ready=1, setup=10, close=15),
        'BANK': dict(n=96, ok=96, put=288, get=288, clear=96, save=1, load=2, wipe=3),
        'RUSE': dict(calls=96, active=96, want2=96, want3=96, used2=96, used3=96),
        'GRID': dict(links=95, skips=95, mhz=240),
        'MASK': dict(m1_0=96, m0_0=96-grants, m0_1=grants),
        'FULL': dict(status0=passed),
        'SI': dict(si_pairs=96, si_cap=96, si_attempts=96, grants=grants, si_crc=passed),
        'DUAL': dict(two=95, count=95, above=1, min=9600000, max=9600001, total=95 * 9600000 + 1),
        'SCHED': dict(plan=2),
        'GAP': dict(g=grants, x=failed, i1=passed, ap=512*passed, ae=512*passed,
                    xp=512*failed, xe=512*failed),
        'MIB': dict(direct=1, matches=1, age_ms=5*(2+first), probe2_ms=5*(5-first),
                    probes40=2, hits40=2)
    }
    for original in empty[3:]:
        tag, *tokens = original.decode('ascii').split()
        counters = {k: int(v) for k, v in (token.split('=') for token in tokens)}
        counters.update(values.get(tag, {}))
        yield base.line(tag, list(counters), **counters)


def replay(index, records, factory=host.TruthRecords):
    """El sustituto de UART solo lee memoria y no duerme al simular el arranque."""
    row = dict(mode=2 + index % 2, inv=int(2 <= index <= 5), index=index + 1,
               trace=[], ph=[], status='started')
    clock = SimpleNamespace(monotonic=count(time.monotonic(), 0.1).__next__, sleep=lambda n: None)
    with base.SyntheticStream(b'\r\n'.join(records) + b'\r\n') as stream, patch.object(phase_host, 'time', clock):
        phase_host.session(stream, row, factory(base.cd, row))
    return row


class TruthTests(unittest.TestCase):
    """Los contadores antiguos se comparan campo por campo sin reclasificar series."""

    @classmethod
    def setUpClass(cls):
        cls.rows = [replay(i, session(i, [*rounds(), END])) for i in range(8)]

    def test_equivalence(self):
        """Los ocho reinicios incluyen un intervalo un ciclo por encima de la meta."""
        for index, row in enumerate(self.rows):
            with self.subTest(index=index):
                prior = replay(index, session(index, []), balance_host.BalanceRecords)
                self.assertEqual({k: v for k, v in row.items() if k != 'truth'}, prior)
                self.assertEqual(balance_metrics.validate(row, index), balance_metrics.validate(prior, index))
                stats = host.audit_truth(row)
                self.assertEqual(stats, dict(tr1_packets=22, tr1_pairs=44, tr1_calls=3,
                                             tr1_cycles=198, tr1_peak=78))
                old = balance_host.validate(prior, index)
                old.update(stats)
                self.assertEqual(host.validate(row, index), old)
                self.assertEqual(row['truth']['pairs'], [list(MEASURED.get(i, ABSENT)) for i in range(44)])

    def test_empty_and_observer(self):
        """Preserva errores de formato y esquema sin guardar las lineas rechazadas."""
        mask = base.mask()
        for candidate in (mask, mask[:-1] + b'\xff', mask + b' confirmed=0'):
            with self.subTest(valid=candidate == mask):
                lines = list(base.empty_session(candidate))
                original = base.replay(balance_host.BalanceRecords, lines, True)
                lines.insert(3, EMPTY)
                row, totals, error = base.replay(host.TruthRecords, lines, True)
                if candidate == mask:
                    self.assertEqual(host.validate(row, 0)['tr1_pairs'], 0)
                else:
                    self.assertIs(error[0], ValueError)
                    self.assertNotIn('mask', row)
                row.pop('truth')
                self.assertEqual((row, totals, error), original)

    def test_bad_wire(self):
        """Ninguna copia defectuosa puede ser reemplazada por la otra ronda."""
        p = rounds()
        cases = {
            'crc': [tr1(1, 0, corrupt=True)], 'version': [tr1(2, 0)],
            'orden': [p[1]], 'duplicado': [p[0], p[0]],
            'incompleto': [*p[:-1], END], 'omision': [*p[:11], *p[12:]],
            'extra': [*p, p[-1]], 'sin cierre': p,
            'copias': [*p[:11], tr1(129, 0, {})], 'intercalado': [p[0], b'OTRO'],
            'no ASCII': [p[0][:-1] + b'\xff'], 'truncado': [p[0][:-1]],
            'prefijo': [b' ' + p[0]], 'relleno': [p[0][:-1] + b'='],
            'parcial': [tr1(1, 0, {0: (0, 65535, 0)})],
            'Y1 antes': [base.packet(0, 0), p[0]], 'TR1 tarde': [EMPTY, p[0]],
            'cierre duplicado': [EMPTY, EMPTY], 'falta TR1END': [],
            'cierre sobrante': [*p, EMPTY], 'cierre sin pares': [END],
            'sin barrido Y1': [*p, END], 'cierre extra': [EMPTY + b' otro=0'],
            'no canonico': [EMPTY.replace(b'count=0', b'count=00')],
            'autoprueba': [EMPTY[:-1] + b'0'], 'error interno': [EMPTY.replace(b'err=0', b'err=1')],
            'coste sin medidas': [EMPTY.replace(b'cycles=0', b'cycles=1')]
        }
        for case, prefix in cases.items():
            with self.subTest(case=case):
                row, _, error = base.replay(host.TruthRecords, [*prefix, *base.trailer(0)], False)
                self.assertIs(error[0], ValueError)
                self.assertFalse(any(row['observer'].values()))
                if case in ('crc', 'no ASCII', 'copias', 'truncado', 'parcial', 'incompleto'):
                    self.assertNotIn('truth', row)

    def test_packet_mutations(self):
        """Invierte cada bit y ensaya cada omision, duplicado e intercambio."""
        original = [p[4:] for p in rounds()]
        fields = {k: int(v) for k, v in (t.split('=') for t in END.decode().split()[1:])}

        def reject(packets):
            """La ultima omision puede detectarse solo al recibir el cierre."""
            reader = host.Rounds()
            with self.assertRaises(ValueError):
                for payload in packets:
                    reader.add(payload)
                reader.finish(fields)

        for i, text in enumerate(original):
            reject(original[:i] + original[i+1:])
            reject(original[:i] + [text] + original[i:])
            wire = bytearray(base64.b64decode(text))
            for bit in range(8 * len(wire)):
                wire[bit // 8] ^= 1 << (bit % 8)
                reject(original[:i] + [base64.b64encode(wire)] + original[i+1:])
                wire[bit // 8] ^= 1 << (bit % 8)
        for i, j in combinations(range(len(original)), 2):
            swapped = original.copy()
            swapped[i], swapped[j] = swapped[j], swapped[i]
            reject(swapped)

    def test_cross_checks(self):
        """Dos TR1 coherentes con CRC correcto pueden contradecir la primera lectura."""
        for case, changes in {
            'directa ausente': {0: ABSENT, 2: (1, 0, 3)},
            'rescate ausente': {1: ABSENT, 3: (1, 0, 3)},
            'suma fallida': {43: ABSENT, 4: (1, 0, 3)},
            'error fuera': {0: (55, 2, 5)}, 'rotacion fuera': {1: (3, 4, 53)},
            'exceso ceros': {43: (0, 57, 0)}
        }.items():
            with self.subTest(case=case):
                row = replay(0, session(0, [*rounds(MEASURED | changes), END]))
                with self.assertRaisesRegex(ValueError, 'TR1'):
                    host.validate(row, 0)
        # Cambiar el K en las dos copias Y1 conserva el transporte y rompe la suma.
        for change, value in [('k', 88), ('step', 3), ('dt', 0), ('rv', 1), ('phase', 6)]:
            with self.subTest(change=change):
                row = deepcopy(self.rows[0])
                k = dict(k=13, step=3, dt=8, rv=5, phase=4)[change]
                for j in (11, 96 + 11):
                    fields = list(span_wire.decode(row['transport']['packets'][j].encode('ascii')))
                    fields[k] = value
                    row['transport']['packets'][j] = packet(b'Y1', span_wire.BODY.pack(*fields))[3:].decode()
                row['qual' if change == 'k' else 'ph'][11][change] = value
                span_wire.audit_transport(row)
                with self.assertRaises(ValueError):
                    host.audit_truth(row)

    def test_saved(self):
        """Reproduce esquemas, copias Y1, costes enteros y ausencias del JSON."""
        for key, value in (('count', 43), ('err', 1), ('self', True), ('self', 0), ('calls', 2),
                           ('peak', 0), ('peak', 197), ('peak', 2**32), ('cycles', 235),
                           ('cycles', -1), ('cycles', 2**64), ('otro', 0)):
            with self.subTest(field=key, value=value):
                row = deepcopy(self.rows[0])
                row['truth'][key] = value
                with self.assertRaises(ValueError):
                    host.audit_truth(row)
        for case in ('booleano', 'triple', 'tr1', 'omitida', 'metadatos', 'danada', 'observador'):
            with self.subTest(case=case):
                row = deepcopy(self.rows[0])
                if case == 'booleano':
                    row['truth']['pairs'][-1][0] = False
                elif case == 'triple':
                    row['truth']['pairs'][0][0] += 1
                elif case == 'tr1':
                    row['truth']['packets'][0] = tr1(1, 0, corrupt=True)[4:].decode()
                elif case == 'omitida':
                    row['transport']['packets'].pop(0)
                    row['transport']['missing'][0].append(0)
                elif case == 'metadatos':
                    row['qual'][8]['k'] += 8
                elif case == 'danada':
                    row['transport']['damaged'] = 1
                else:
                    row['observer']['length'] = 1
                with self.assertRaises(ValueError):
                    host.validate(row, 0)

    def test_cli(self):
        """Comprueba las dos entradas en memoria sin abrir archivo de salida ni puerto."""
        image = b'imagen sintetica'
        data = dict(order='23232323', sha256=hashlib.sha256(image).hexdigest(), sessions=self.rows)
        with patch.object(host.follow_host, 'run') as run, patch.object(host, 'configure'), \
                patch.object(host, 'IMAGE') as local, patch.object(Path, 'read_text') as read, \
                patch.object(Path, 'read_bytes') as binary, redirect_stdout(StringIO()) as output:
            local.read_bytes.return_value = image
            binary.return_value = b'imagen incorrecta'
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['OFFLINE', 'otra.bin', 'sin_archivo.json'])
            run.assert_not_called()
            read.return_value = json.dumps(data)
            self.assertEqual(host.main(['sin_archivo.json']), 0)
            self.assertIn('sobre 40 ms 8/760', output.getvalue())
            self.assertIn("'tr1_packets': 176", output.getvalue())
            self.assertIn("'tr1_peak': 78", output.getvalue())
            read.return_value = json.dumps(data | {'sessions': self.rows[:-1]})
            self.assertEqual(host.main(['sin_archivo.json']), 1)
            read.return_value = json.dumps(data | {'sha256': '0' * 64})
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['sin_archivo.json'])
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
