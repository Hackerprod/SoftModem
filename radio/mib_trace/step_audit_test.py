# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas offline del auditor STEP con datos sinteticos y earlycheck local."""
import json
from pathlib import Path
import unittest

import step_audit


class StepAuditTest(unittest.TestCase):
    """Verifica decisiones observables sin abrir hardware ni fijar capturas en codigo."""

    def test_primary_extracts_step_interval_and_keeps_unassigned_code(self):
        """Distingue causas temporales y deja codigo cero sin inferencia externa."""
        y = bytearray(105)
        y[4:8] = (0).to_bytes(4, 'little', signed=True)
        y[20:28] = (-1).to_bytes(8, 'little', signed=True)
        y[3] = 6
        c = bytearray(72)
        c[64] = 2
        cstatus = bytearray(72)
        cstatus[67] = 10
        result = step_audit.primary_row(0, bytes(y), bytes(c), cstatus[67] & 15)
        self.assertEqual(result['mismatch'], [False, True])
        self.assertEqual(result['cause'], 'intervalo')
        c[64] = 0
        y[20:28] = (0).to_bytes(8, 'little', signed=True)
        result = step_audit.primary_row(0, bytes(y), bytes(c), 0)
        self.assertEqual(result['cause'], 'predicado superado')

    def test_earlycheck_s1_is_read_from_disk_and_compared(self):
        """Contrasta los ocho primeros step/dt contra earlycheck sin incluirlos aqui."""
        path = Path(__file__).with_name('earlycheck.json')
        source = json.loads(path.read_text(encoding='utf-8-sig'))
        self.assertEqual(source['sha256'], step_audit.IMAGE_SHA256)
        first = source['sessions'][0]
        self.assertEqual(first['index'], 1)
        self.assertEqual(first['mode'], int(source['order'][0]))
        self.assertGreaterEqual(len(first['ph']), 8)
        for i, saved in enumerate(first['ph'][:8]):
            y = bytearray(105)
            y[4:8] = int(saved['step']).to_bytes(4, 'little', signed=True)
            y[20:28] = int(saved['dt']).to_bytes(8, 'little', signed=True)
            y[3] = 6 if saved['ok'] else 0
            raw = bytearray(72)
            raw[64] = 0
            result = step_audit.primary_row(i, bytes(y), bytes(raw), 0)
            self.assertEqual((result['step'], result['dt']), (saved['step'], saved['dt']))

    def test_packet_reader_rejects_noncanonical_base64_and_crc(self):
        """Rechaza texto y CRC alterados sin reparar ni omitir el registro."""
        encoded = step_audit.base64.b64encode(bytes(72)).decode('ascii')
        with self.assertRaises(ValueError):
            step_audit.frame(encoded[:-1] + ('A' if encoded[-1] != 'A' else 'B'), 72, 'C1')


if __name__ == '__main__':
    unittest.main()
