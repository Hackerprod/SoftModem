# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas en memoria del lector STEP, incluidos cierres con error."""
import unittest
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock

import step_host
from step_host import StepReader


def packet(tag, char):
    """Crea texto base64 de tamano de protocolo sin necesitar datos reales."""
    size = {b'C1': 96, b'F1': 112, b'Y1': 140}[tag]
    return tag + b' ' + char * size


class StepReaderTest(unittest.TestCase):
    """Comprueba orden, almacenamiento y cierre de las tres etapas."""
    def setUp(self):
        self.row = {'index': 1, 'mode': 2, 'inv': 0, 'status': 'started'}
        self.reader = StepReader(self.row)

    def test_all_stages_and_error_close_keep_later_packets(self):
        """Un err declarado no corta el drenaje de las etapas posteriores."""
        lines = [packet(b'C1', b'A'), b'C1END count=1 err=2',
                 packet(b'F1', b'B'), b'F1END count=1 err=0',
                 packet(b'Y1', b'C'), b'Y1END count=1 err=0',
                 b'MIB opaque counters']
        for line in lines[:-1]:
            self.assertFalse(self.reader.consume(line))
        self.assertTrue(self.reader.consume(lines[-1]))
        self.assertEqual(self.row['coast'], {'packets': ['A' * 96], 'count': 1, 'err': 2})
        self.assertEqual(self.row['focal']['packets'], ['B' * 112])
        self.assertEqual(self.row['transport']['packets'], ['C' * 140])
        self.assertEqual(self.row['unexpected'], [])

    def test_out_of_order_and_unexpected_formats_are_marked_not_saved(self):
        """El contenido inesperado se marca sin almacenarlo como trama."""
        self.reader.consume(packet(b'F1', b'X'))
        self.reader.consume(b'noise must not be stored')
        self.reader.consume(b'C1END count=0 err=1')
        self.reader.consume(packet(b'F1', b'Y'))
        self.assertEqual(self.row['coast']['packets'], [])
        self.assertEqual(self.row['focal']['packets'], ['Y' * 112])
        self.assertEqual(self.row['unexpected'], ['packet order'])

    def test_device_error_is_marked_and_later_records_can_be_drained(self):
        """Una linea de error no se guarda como texto y no impide consumir despues."""
        self.assertFalse(self.reader.consume(b'ERR device=17'))
        self.assertFalse(self.reader.consume(packet(b'C1', b'Z')))
        self.assertEqual(self.row['coast']['packets'], ['Z' * 96])
        self.assertEqual(self.row['unexpected'], ['device error'])

    def test_run_uses_memory_port_and_fixed_inversion_order(self):
        """El recorrido completo no abre un puerto real y emite cuatro intentos fijos."""
        class FakeHash:
            """Provee la huella prevalidada en la prueba sin leer un binario."""
            def hexdigest(self):
                return step_host.EARLY_SHA256

        class FakePort:
            """Simula reset, consola de arranque y salida STEP en memoria."""
            def __init__(self):
                self.dtr = False
                self._rts = False
                self.commands = []
                self.buffer = bytearray()
                self.boot = [b'CHECK ok=1\n', b'READY\n']

            @property
            def rts(self):
                return self._rts

            @rts.setter
            def rts(self, value):
                self._rts = value
                if value is False:
                    self.boot = [b'CHECK ok=1\n', b'READY\n']

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def reset_input_buffer(self):
                self.buffer.clear()

            def readline(self):
                if not self.boot:
                    return b''
                line = self.boot.pop(0)
                if line.startswith(b'CHECK '):
                    time.sleep(.06)
                return line

            @property
            def in_waiting(self):
                return len(self.buffer)

            def read(self, size):
                part = bytes(self.buffer[:size])
                del self.buffer[:size]
                return part

            def write(self, data):
                self.commands.append(data)
                command = data.removeprefix(b'inv ')
                if command.startswith((b'phase2 ', b'phase3 ')):
                    self.buffer.extend(b'C1 ' + b'A'*96 + b'\nC1END count=1 err=0\n')
                    self.buffer.extend(b'F1 ' + b'B'*112 + b'\nF1END count=1 err=0\n')
                    self.buffer.extend(b'Y1 ' + b'C'*140 + b'\nY1END count=1 err=0\n')
                    self.buffer.extend(b'MIB aggregate\n')
                return len(data)

        port = FakePort()
        with TemporaryDirectory() as folder:
            output = Path(folder) / 'stepcheck.json'
            with mock.patch('pathlib.Path.read_bytes', return_value=b'in-memory'), \
                 mock.patch.object(step_host.hashlib, 'sha256', return_value=FakeHash()), \
                 mock.patch('collect_dual.serial.Serial', return_value=port):
                result = step_host.run('RAM', 'early.bin', str(output))
            self.assertEqual(result, 0)
            self.assertEqual(len(port.commands), 4)
            self.assertEqual([command.startswith(b'inv ') for command in port.commands],
                             [False, False, True, True])
            self.assertEqual([row['status'] for row in __import__('json').loads(
                output.read_text())['sessions']], ['recorded'] * 4)


if __name__ == '__main__':
    unittest.main()
