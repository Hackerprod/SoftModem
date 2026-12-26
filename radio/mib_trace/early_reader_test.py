# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas en memoria de versiones, enlaces y calidad compacta EARLY."""
import base64
import struct
import unittest
import zlib
from types import SimpleNamespace

import coast_wire
import early_wire as wire


def _sealed(body):
    """Agrega CRC32 little endian a un cuerpo de prueba."""
    body = bytes(body)
    return body + struct.pack('<I', zlib.crc32(body))


def _b64(raw):
    """Codifica un paquete de prueba en base64 canonico."""
    return base64.b64encode(raw).decode('ascii')


def _row(version=wire.VERSIONS[0], *, quality=(1, 2, 3, 4)):
    """Construye una fila F1 con tres padres C1 y sin acceso externo."""
    row = {'mode': 2, 'inv': 0, 'coast': {'packets': []}}
    parents = []
    for index in range(wire.LINKS):
        body = struct.pack('<BBBBI', wire.C1_VERSIONS[0], index, 2, 0, 0) + bytes(60)
        parents.append(_sealed(body))
    row['coast']['packets'] = [_b64(parent) for parent in parents]
    link = 0
    for parent in parents:
        link = zlib.crc32(parent[:-4], link)
    packet = bytearray(struct.pack('<BBBBI', version, 0, 2, 0, link))
    measure = (2 | (1 << 3) | (10 << 34) | (20 << 41)).to_bytes(6, 'little')
    packed = sum(value << (12 * index) for index, value in enumerate(quality)).to_bytes(6, 'little')
    for _ in range(6):
        packet.extend(measure)
        packet.extend(packed)
    return row, _b64(_sealed(packet))


class EarlyWireTests(unittest.TestCase):
    """Asegura que el parser EARLY sea estricto y no cruce generaciones."""

    def test_versions_and_parent_link_are_required(self):
        row, text = _row()
        self.assertEqual(len(wire._packet(row, 0, text)), 6)
        old_row, old_text = _row(6)
        with self.assertRaisesRegex(ValueError, 'version'):
            wire._packet(old_row, 0, old_text)
        row['coast']['packets'][0] = row['coast']['packets'][0][:-4] + 'AAAA'
        with self.assertRaises(ValueError):
            wire._packet(row, 0, text)

    def test_little_endian_fields_and_exact_boundaries(self):
        raw = sum(value << (12 * index) for index, value in enumerate((0, 1, 4094, 4094)))
        self.assertEqual(wire._fields(raw.to_bytes(6, 'little')), (0, 1, 4094, 4094))
        self.assertEqual(wire._fields(bytes.fromhex('ff ff ff ff ff ff')),
                         (4095, 4095, 4095, 4095))

    def test_absence_requires_all_four_sentinels(self):
        row, text = _row(quality=(4095, 4095, 4095, 4095))
        self.assertEqual(wire._packet(row, 0, text)[0][1], (4095, 4095, 4095, 4095))

    def test_mixed_sentinel_is_rejected(self):
        with self.assertRaisesRegex(ValueError, '4095 mixto'):
            wire._fields(bytes.fromhex('ff 0f 00 00 00 00'))
        row, text = _row(quality=(4095, 0, 4095, 4095))
        with self.assertRaisesRegex(ValueError, '4095 mixto'):
            wire._packet(row, 0, text)

    def test_state_three_can_have_identical_rounded_outputs(self):
        left = SimpleNamespace(d0=120, clip=4, code=2)
        right = SimpleNamespace(d0=120, clip=4, code=2)
        wire._check_change_scope(left, right, (100, 100, 200, 300), False, 3, 40)
        changed = SimpleNamespace(d0=121, clip=4, code=2)
        with self.assertRaisesRegex(ValueError, 'cambio nulo'):
            wire._check_change_scope(left, changed, (100, 101, 200, 300), False, 2, 40)
        with self.assertRaisesRegex(ValueError, 'identidad'):
            wire._check_change_scope(left, changed, (100, 101, 200, 300), True, 3, 40)

    def test_state_witness_rejects_absence_and_treatment_swaps(self):
        with self.assertRaisesRegex(ValueError, 'asignacion'):
            wire._check_state(0, True, False, 12)
        with self.assertRaisesRegex(ValueError, 'tratada'):
            wire._check_state(1, True, True, 12)
        with self.assertRaisesRegex(ValueError, 'tratada'):
            wire._check_state(2, True, False, 12)
        wire._check_state(2, True, True, 12)
        wire._check_state(1, True, False, 12)
        wire._check_state(0, False, False, 12)

    def test_transport_missing_or_damaged_fails_closed(self):
        good = {'y1_packets': 2 * coast_wire.SLOTS, 'y1_missing': [], 'y1_damaged': []}
        wire._check_transport(good)
        with self.assertRaisesRegex(ValueError, 'Y1 incompletas'):
            wire._check_transport({**good, 'y1_missing': [4]})
        with self.assertRaisesRegex(ValueError, 'Y1 incompletas'):
            wire._check_transport({**good, 'y1_damaged': [9]})

    def test_historical_c1_versions_cannot_be_read_as_early(self):
        old = bytearray(68)
        old[:8] = struct.pack('<BBBBI', 4, 0, 2, 0, 0)
        row = {'mode': 2, 'inv': 0, 'transport': {'packets': [None] * (2 * coast_wire.SLOTS)},
               'coast': {'packets': [_b64(_sealed(old))] * (2 * coast_wire.PAIRS),
                         'count': coast_wire.PAIRS, 'err': 0}}
        with self.assertRaisesRegex(ValueError, 'version'):
            wire._c1_packets(row)


if __name__ == '__main__':
    unittest.main()
