# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de F1 PRISM con registros sinteticos en memoria."""
import base64
from contextlib import redirect_stdout
from io import StringIO
import struct
import unittest
from unittest.mock import patch
import zlib

import coast_wire
import focal_reader_test
import focal_host
import prism_scope
import prism_wire as wire


def _seal(raw):
    """Calcula el CRC final del paquete sin delegar la serializacion al lector."""
    body = bytes(raw[:-4])
    return body + struct.pack('<I', zlib.crc32(body))


def _measure(cfi, *, tie=False, merit=0, margin=0, d=50, c=60):
    """Codifica los 48 bits del contrato, incluidos los dos campos de siete bits."""
    signed = merit & 0x7fff
    value = cfi | (int(tie) << 2) | (1 << 3) | (signed << 4) | (margin << 19)
    return (value | (d << 34) | (c << 41)).to_bytes(6, 'little')


def _row():
    """Usa C1/Y1 sinteticos existentes y sustituye F1 por el contrato PRISM."""
    row = focal_reader_test.synthetic(0, focal_reader_test.A)
    observations = coast_wire.unpack(row)
    packets = []
    for turn, version in enumerate(wire.VERSIONS):
        for group in range(wire.GROUPS):
            start = turn * coast_wire.PAIRS + wire.LINKS * group
            c1 = [base64.b64decode(text) for text in row['coast']['packets'][start:start + 3]]
            link = zlib.crc32(b''.join(packet[:-4] for packet in c1))
            raw = bytearray(struct.pack('<BBBBI', version, group, row['mode'], row['inv'], link))
            for offset in range(6):
                observation = observations[group * 6 + offset]
                for arm in (observation.a, observation.b):
                    raw.extend(_measure(arm.cfi if arm.grant else 1))
            raw = _seal(raw + b'\0\0\0\0')
            packets.append(base64.b64encode(raw).decode('ascii'))
    row['focal'] = dict(packets=packets, count=16, err=0)
    return row


class PrismReaderTests(unittest.TestCase):
    """Cubre versiones, enlaces, CRC, campos compactos, sentinelas y veto tecnico."""

    def test_full_synthetic_record_uses_only_5_and_133(self):
        row = _row()
        self.assertEqual(tuple(wire._packet(row, index, text)[0].cfi
                               for index, text in enumerate(row['focal']['packets'])),
                         (wire._packet(row, 0, row['focal']['packets'][0])[0].cfi,) * 32)
        self.assertEqual(len(wire.unpack(row)), 96)
        self.assertEqual(tuple(wire._body(text, 'F1')[0] for text in row['focal']['packets']),
                         (5,) * 16 + (133,) * 16)

    def test_admitted_row_counts_exactly_32_f1_packets(self):
        row = _row()
        with patch.object(prism_scope.buoy, 'memory', return_value=(1, 1, 1, 1)):
            counts = prism_scope.validate(row, 0, 'prism_a.json')
        self.assertEqual(counts['F1'], 32)

    def test_crc_corruption_is_rejected(self):
        row = _row()
        text = row['focal']['packets'][0]
        raw = bytearray(base64.b64decode(text))
        raw[10] ^= 1
        row['focal']['packets'][0] = base64.b64encode(raw).decode('ascii')
        with self.assertRaises(ValueError):
            wire.unpack(row)

    def test_recalculated_crc_does_not_admit_invalid_d(self):
        row = _row()
        raw = bytearray(base64.b64decode(row['focal']['packets'][0]))
        value = int.from_bytes(raw[8:14], 'little')
        value = (value & ~(0x7f << 34)) | (123 << 34)
        raw[8:14] = value.to_bytes(6, 'little')
        raw = _seal(raw)
        row['focal']['packets'][0] = base64.b64encode(raw).decode('ascii')
        with self.assertRaisesRegex(ValueError, 'D F1 fuera de rango'):
            wire.unpack(row)

    def test_crc_recalculated_with_wrong_link_is_rejected(self):
        row = _row()
        raw = bytearray(base64.b64decode(row['focal']['packets'][0]))
        raw[4] ^= 1
        row['focal']['packets'][0] = base64.b64encode(_seal(raw)).decode('ascii')
        with self.assertRaisesRegex(ValueError, 'enlace F1 a C1 incorrecto'):
            wire.unpack(row)

    def test_versions_are_exclusive(self):
        row = _row()
        raw = bytearray(base64.b64decode(row['focal']['packets'][0]))
        raw[0] = 4
        row['focal']['packets'][0] = base64.b64encode(_seal(raw)).decode('ascii')
        with self.assertRaisesRegex(ValueError, 'version'):
            wire.unpack(row)

    def test_zero_energy_sentinels_and_diagnostic_copies(self):
        zero = (1 | 4 | 8 | (127 << 34) | (127 << 41)).to_bytes(6, 'little')
        self.assertEqual(wire._measurement(zero).d, 127)
        self.assertEqual(wire._measurement(zero).c, 127)
        row = _row()
        self.assertTrue(all(code == 0 for _, _, code, _ in
                            prism_scope.diagnostics(row, required_zero=True)))

    def test_failed_calibration_is_read_without_y1(self):
        row = _row()
        row['coast']['err'] = 1
        for turn in (0, 1):
            class_pos = turn * coast_wire.PAIRS + 16
            raw = bytearray(base64.b64decode(row['coast']['packets'][class_pos]))
            raw[64] = 3
            row['coast']['packets'][class_pos] = base64.b64encode(_seal(raw)).decode('ascii')
            status_pos = turn * coast_wire.PAIRS
            raw = bytearray(base64.b64decode(row['coast']['packets'][status_pos]))
            raw[67] = (raw[67] & 0xf0) | 10
            row['coast']['packets'][status_pos] = base64.b64encode(_seal(raw)).decode('ascii')
        row.pop('transport', None)
        self.assertEqual(prism_scope.check_failed_diagnostic(row, 0), 3)

    def test_failed_diagnostic_rejects_changed_status_or_class(self):
        row = _row()
        row['coast']['err'] = 1
        for turn in (0, 1):
            class_pos = turn * coast_wire.PAIRS + 16
            raw = bytearray(base64.b64decode(row['coast']['packets'][class_pos]))
            raw[64] = 3
            row['coast']['packets'][class_pos] = base64.b64encode(_seal(raw)).decode('ascii')
            status_pos = turn * coast_wire.PAIRS
            raw = bytearray(base64.b64decode(row['coast']['packets'][status_pos]))
            raw[67] = (raw[67] & 0xf0) | 10
            row['coast']['packets'][status_pos] = base64.b64encode(_seal(raw)).decode('ascii')
        status_row = __import__('copy').deepcopy(row)
        pos = coast_wire.PAIRS
        raw = bytearray(base64.b64decode(status_row['coast']['packets'][pos]))
        raw[67] = (raw[67] & 0xf0) | 9
        status_row['coast']['packets'][pos] = base64.b64encode(_seal(raw)).decode('ascii')
        with self.assertRaises(ValueError):
            prism_scope.check_failed_diagnostic(status_row, 0)
        class_row = __import__('copy').deepcopy(row)
        pos = coast_wire.PAIRS + 16
        raw = bytearray(base64.b64decode(class_row['coast']['packets'][pos]))
        raw[64] = 4
        class_row['coast']['packets'][pos] = base64.b64encode(_seal(raw)).decode('ascii')
        with self.assertRaises(ValueError):
            prism_scope.check_failed_diagnostic(class_row, 0)
        index_row = __import__('copy').deepcopy(row)
        pos = coast_wire.PAIRS
        raw = bytearray(base64.b64decode(index_row['coast']['packets'][pos]))
        raw[1] = 1
        index_row['coast']['packets'][pos] = base64.b64encode(_seal(raw)).decode('ascii')
        with self.assertRaises(ValueError):
            prism_scope.check_failed_diagnostic(index_row, 0)
        closure_row = __import__('copy').deepcopy(row)
        for turn in (0, 1):
            pos = turn * coast_wire.PAIRS + 16
            raw = bytearray(base64.b64decode(closure_row['coast']['packets'][pos]))
            raw[64] = 9
            closure_row['coast']['packets'][pos] = base64.b64encode(_seal(raw)).decode('ascii')
        self.assertEqual(prism_scope.check_failed_diagnostic(closure_row, 0), 9)
        reserved_row = __import__('copy').deepcopy(row)
        for turn in (0, 1):
            pos = turn * coast_wire.PAIRS + 16
            raw = bytearray(base64.b64decode(reserved_row['coast']['packets'][pos]))
            raw[64] = 8
            reserved_row['coast']['packets'][pos] = base64.b64encode(_seal(raw)).decode('ascii')
        with self.assertRaises(ValueError):
            prism_scope.check_failed_diagnostic(reserved_row, 0)

    def test_focal_records_consumes_prism_f1_offline(self):
        row = _row()
        source = focal_reader_test.records(0, focal_reader_test.A)
        c1_end = next(i for i, line in enumerate(source) if line.startswith(b'C1END'))
        y1_start = next(i for i, line in enumerate(source) if line.startswith(b'Y1 '))
        new_lines = [b'F1 ' + value.encode('ascii') for value in row['focal']['packets']]
        new_lines.append(b'F1END count=16 err=0')
        stream = [*source[:c1_end + 1], *new_lines, *source[y1_start:]]
        with patch.object(focal_host, 'wire', wire):
            observed = focal_reader_test.replay(stream, 0, focal_reader_test.A)
        self.assertEqual(observed['focal']['count'], 16)
        self.assertEqual(len(wire.unpack(observed)), 96)


if __name__ == '__main__':
    unittest.main()
