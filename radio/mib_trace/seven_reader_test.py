# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas en RAM del contrato C1/F1 SEVEN, con CRC y enlaces reales."""
import base64
import copy
import struct
from pathlib import Path
import unittest
from unittest.mock import patch
import zlib

import coast_wire
import focal_reader_test
import seven_scope
import seven_wire as wire


def _seal(raw):
    """Cierra un paquete little-endian con CRC32 independiente."""
    return bytes(raw[:-4]) + struct.pack('<I', zlib.crc32(raw[:-4]))


def _measure(cfi, *, d=50, c=60):
    """Empaqueta una medicion de control valida de seis bytes."""
    value = cfi | (1 << 3) | (d << 34) | (c << 41)
    return value.to_bytes(6, 'little')


def _treated(i, inv):
    """Replica el calendario de control y tratamiento fijado para cada PH."""
    j = (i - coast_wire.CALIBRATION) // 2
    return j % 6 != 0 or bool((j >= 24) ^ bool(inv))


def _row(overrides=None):
    """Recodifica una captura sintetica previa solo en memoria para SEVEN."""
    row = focal_reader_test.synthetic(0, focal_reader_test.A)
    observations = coast_wire.unpack(row)
    states = {}
    for x in observations:
        states[x.i] = 0 if not x.b.grant else 2 if _treated(x.i, row['inv']) else 1
    states.update(overrides or {})
    packets = []
    for pos, text in enumerate(row['coast']['packets']):
        turn, index = divmod(pos, coast_wire.PAIRS)
        raw = bytearray(base64.b64decode(text))
        raw[0] = wire.C1_VERSIONS[turn]
        if index >= 24:
            witness = 0
            for k in range(4):
                ph = coast_wire.CALIBRATION + (index - 24) * 4 + k
                witness |= states[ph] << (2 * k)
            raw[64] = witness
        packets.append(base64.b64encode(_seal(raw)).decode('ascii'))
    row['coast']['packets'] = packets
    row['coast']['count'] = coast_wire.PAIRS
    row['coast']['err'] = 0
    _rebuild_f1(row, observations)
    return row


def _rebuild_f1(row, observations, mutation=None):
    """Enlaza dos rondas F1 a C1 y permite mutaciones realistas solo en RAM."""
    result = []
    for turn, version in enumerate(wire.VERSIONS):
        for group in range(wire.GROUPS):
            start = turn * coast_wire.PAIRS + wire.LINKS * group
            parents = [base64.b64decode(t) for t in row['coast']['packets'][start:start + wire.LINKS]]
            link = zlib.crc32(b''.join(parent[:-4] for parent in parents))
            raw = bytearray(struct.pack('<BBBBI', version, group, row['mode'], row['inv'], link))
            for local in range(6):
                x = observations[group * 6 + local]
                for side, arm in enumerate((x.a, x.b)):
                    measure = _measure(arm.cfi if arm.grant else 1)
                    if mutation == (x.i, side):
                        value = int.from_bytes(measure, 'little') ^ (1 << 34)
                        measure = value.to_bytes(6, 'little')
                    raw.extend(measure)
            result.append(base64.b64encode(_seal(raw + b'\0\0\0\0')).decode('ascii'))
    row['focal'] = dict(packets=result, count=wire.GROUPS, err=0)


class SevenReaderTests(unittest.TestCase):
    """Cubre transporte, versiones, testigos, F1, estados y negativas recodificadas."""

    def test_versions_links_and_six_byte_payload(self):
        row = _row()
        self.assertEqual(len(wire.unpack(row)), 96)
        self.assertEqual(tuple(wire._body(text, 'F1')[0] for text in row['focal']['packets']),
                         (6,) * 16 + (134,) * 16)

    def test_admitted_session_runs_all_inherited_validators(self):
        row = _row()
        versions = coast_wire.VERSIONS
        with patch.object(seven_scope.buoy, 'memory', return_value=(1, 1, 1, 1)):
            counts = seven_scope.validate(row, 0, 'seven_a.json')
        self.assertEqual(counts['F1'], wire.COPIES)
        self.assertEqual(coast_wire.VERSIONS, versions)

    def test_crc_corruption_is_rejected(self):
        row = _row()
        raw = bytearray(base64.b64decode(row['focal']['packets'][0]))
        raw[10] ^= 1
        row['focal']['packets'][0] = base64.b64encode(raw).decode('ascii')
        with self.assertRaisesRegex(ValueError, 'CRC'):
            wire.unpack(row)

    def test_recalculated_crc_does_not_admit_bad_metric(self):
        row = _row()
        raw = bytearray(base64.b64decode(row['focal']['packets'][0]))
        value = int.from_bytes(raw[8:14], 'little')
        raw[8:14] = ((value & ~(0x7f << 34)) | (123 << 34)).to_bytes(6, 'little')
        row['focal']['packets'][0] = base64.b64encode(_seal(raw)).decode('ascii')
        with self.assertRaisesRegex(ValueError, 'D F1 fuera de rango'):
            wire.unpack(row)

    def test_recalculated_crc_does_not_admit_wrong_c1_link(self):
        row = _row()
        raw = bytearray(base64.b64decode(row['focal']['packets'][0]))
        raw[4] ^= 1
        row['focal']['packets'][0] = base64.b64encode(_seal(raw)).decode('ascii')
        with self.assertRaisesRegex(ValueError, 'enlace F1 a C1 incorrecto'):
            wire.unpack(row)

    def test_versions_are_exclusive(self):
        row = _row()
        raw = bytearray(base64.b64decode(row['focal']['packets'][0]))
        raw[0] = 5
        row['focal']['packets'][0] = base64.b64encode(_seal(raw)).decode('ascii')
        with self.assertRaisesRegex(ValueError, 'version'):
            wire.unpack(row)

    def test_recalculated_c1_crc_and_f1_link_do_not_hide_wrong_state(self):
        row = _row()
        observations = wire._unpack_c1(row)
        packet_index = 24 + (10 - coast_wire.CALIBRATION) // 4
        shift = 2 * ((10 - coast_wire.CALIBRATION) % 4)
        for turn in range(2):
            pos = turn * coast_wire.PAIRS + packet_index
            raw = bytearray(base64.b64decode(row['coast']['packets'][pos]))
            raw[64] = (raw[64] & ~(3 << shift)) | (1 << shift)
            row['coast']['packets'][pos] = base64.b64encode(_seal(raw)).decode('ascii')
        _rebuild_f1(row, observations)
        with self.assertRaisesRegex(ValueError, 'estado control/tratada incorrecto'):
            wire.unpack(row)

    def test_state_three_preserves_identical_f1_when_acceptance_differs(self):
        row = _row({10: 3})
        original = wire._unpack_c1(row)
        index = 10 - coast_wire.CALIBRATION
        values = list(original)
        values[index] = values[index]._replace(b=values[index].b._replace(code=9))
        with patch.object(wire, '_unpack_c1', return_value=tuple(values)):
            self.assertEqual(len(wire.unpack(row)), 96)

    def test_state_three_rejects_cross_route_c_d_change_with_valid_crc(self):
        row = _row({10: 3})
        original = wire._unpack_c1(row)
        _rebuild_f1(row, original, mutation=(10, 1))
        values = list(original)
        index = 10 - coast_wire.CALIBRATION
        values[index] = values[index]._replace(b=values[index].b._replace(code=9))
        with patch.object(wire, '_unpack_c1', return_value=tuple(values)):
            with self.assertRaisesRegex(ValueError, 'F1 SEVEN distinto entre rutas'):
                wire.unpack(row)

    def test_f1_stream_consumer_checks_versions_and_close(self):
        row = _row()
        saved = row['focal']
        transport = copy.deepcopy(row['transport'])
        row['focal'] = dict(packets=[], count=None, err=None)
        row['transport'].update(packets=[], damaged=0, count=None)
        for packet in saved['packets']:
            wire.consume(row, ('F1 ' + packet).encode('ascii'))
        wire.consume(row, b'F1END count=16 err=0')
        row['transport'] = transport
        self.assertEqual(len(wire.unpack(row)), 96)

    def test_history_revalidates_legacy_reservations_without_writing(self):
        seen = seven_scope.history(Path(__file__).with_name('sevencheck.json'))
        self.assertEqual({key: len(value) for key, value in seen.items()}, {96: 110, 104: 60})


if __name__ == '__main__':
    unittest.main()
