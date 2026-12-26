# SPDX-License-Identifier: AGPL-3.0-or-later
"""Compara SCRATCH y BALANCE con entradas sinteticas en memoria sin abrir puertos."""
import base64
from io import BytesIO
from itertools import count
from pathlib import Path
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zlib

import balance_host as balance
import collect_dual as cd
import phase_host
import reuse_host
import scratch_host as scratch
import span_wire as wire


def line(tag, keys, **values):
    """Crea una linea sintetica en el orden solicitado sin leer capturas."""
    if isinstance(keys, set):
        keys = sorted(keys)
    return (tag + ''.join(f' {key}={values.get(key, 0)}' for key in keys)).encode('ascii')


def trailer(size):
    """Cierra las dos rondas y entrega ambas filas RUSE al lector habitual."""
    yield line('Y1END', ('count', 'err'), count=size)
    yield line('POOL', scratch.POOL_FIELDS)
    yield line('BANK', wire.BANK_FIELDS)
    for sf in reuse_host.SUBFRAMES:
        yield line('RUSE', reuse_host.RUSE, sf=sf)
    yield line('GRID', cd.GRID, mhz=240)


def mask():
    """Representa el esquema completo de contadores MASK con valores nulos."""
    keys = {'confirmed'} | {f'm{i}_{j}' for i in range(2) for j in range(16)}
    keys.update(f'{k}{i}{j}' for k in 'ab' for i in range(5) for j in range(4))
    return line('MASK', keys)


def empty_session(candidate):
    """Un arranque sin adquisicion permite verificar todo el lector hasta MIB."""
    yield b'CHECK ok=1'
    yield line('LAB', [f't{i}' for i in range(11)])
    yield b'READY'
    yield from trailer(0)
    yield candidate
    yield line('COST', cd.COST)
    yield line('FULL', cd.KEYS)
    yield line('SI', cd.cb.SI_KEYS)
    dual = 'pair jobs joins busy stack one two later count above min max total ready worst best'
    yield line('DUAL', dual.split())
    yield line('SCHED', 'plan cp pss crs probes wait project pairs diff errors valid'.split(), plan=2)
    yield line('BATCH', 'only old new ab ba d5 d6 err fallback pos'.split())
    yield line('GAP', cd.GAP_KEYS | set('i5 i6 i7 i8 cb cr cx ub ur'.split()))
    yield line('HYP', {'mode', 'present', 'uncertain'} | {f'h{i}' for i in range(10)}
               | {f'inferred{i}' for i in range(4)})
    yield line('MIB', cd.cb.MIB)


def packet(turn, index, corrupt=False):
    """Genera un paquete Y1 canonico y opcionalmente altera solo el CRC."""
    fields = list(wire.BODY.unpack(bytes(wire.BODY.size)))
    fields[:2] = wire.VERSIONS[turn], index
    body = wire.BODY.pack(*fields)
    checksum = wire.CRC.pack(zlib.crc32(body) ^ int(corrupt))
    return b'Y1 ' + base64.b64encode(body + checksum)


class SyntheticStream(BytesIO):
    """Entrega fragmentos cortos y descarta las escrituras del lector."""

    @property
    def in_waiting(self):
        return 37

    def reset_input_buffer(self):
        pass

    def write(self, data):
        return len(data)

    def read(self, size=-1):
        data = super().read(size)
        if not data:
            raise AssertionError('fin inesperado de la entrada sintetica')
        return data


def replay(factory, records, session):
    """Devuelve los resultados o el tipo y los argumentos del error original."""
    row = dict(mode=2, inv=0, index=1, trace=[], ph=[], status='started')
    reader = factory(cd, row)
    with SyntheticStream(b''.join(record + b'\r\n' for record in records)) as stream:
        try:
            if session:
                # El reloj local permite pasar la espera de arranque sin dormir.
                clock = SimpleNamespace(monotonic=count(time.monotonic(), 0.1).__next__,
                                        sleep=lambda seconds: None)
                with patch.object(phase_host, 'time', clock):
                    phase_host.session(stream, row, reader)
                return row, scratch.validate(row, 0), None
            for item in reader.records(stream, time.monotonic()):
                if item.startswith(b'GRID '):
                    return row, wire.audit_transport(row), None
            raise AssertionError('falta GRID')
        except (ValueError, RuntimeError) as exc:
            return row, None, (type(exc), exc.args)


class ReaderTests(unittest.TestCase):
    """El unico cambio admitido en cada fila son cinco contadores anonimos."""

    def compare(self, records, session=False, rejected=b'', reason=None):
        """Compara incluso el estado parcial de una lectura fallida."""
        before = replay(scratch.ScratchRecords, records(), session)
        row, totals, error = replay(balance.BalanceRecords, records(), session)
        observer = row.pop('observer')
        self.assertEqual(observer, dict(format=int(reason == 'format'), schema=int(reason == 'schema'),
                                        length=len(rejected), equals=rejected.count(b'='),
                                        non_ascii=sum(b > 127 for b in rejected)))
        self.assertTrue(all(type(v) is int for v in observer.values()))
        self.assertEqual((row, totals, error), before)
        return row, totals, error

    def test_mask(self):
        """Incluye duplicados y dos truncamientos con clases de rechazo distintas."""
        valid = mask()
        cases = [('valido', valid, None),
                 ('truncado', valid[:-1], 'format'),
                 ('incompleto', valid.rsplit(b' ', 1)[0], 'schema'),
                 ('duplicado', valid + b' confirmed=0', 'schema'),
                 ('no_ascii', valid[:-1] + b'\x80\xff', 'format'),
                 ('espacio_final', valid + b' ', 'format')]
        for name, candidate, reason in cases:
            with self.subTest(case=name):
                row, _, error = self.compare(lambda: empty_session(candidate), True,
                                             candidate if reason else b'', reason)
                if reason:
                    self.assertIs(error[0], ValueError)
                    self.assertNotIn('mask', row)
                else:
                    self.assertIsNone(error)
                    self.assertEqual(row['status'], 'complete')
                    self.assertEqual(len(row['mask']), 73)

    def test_other_parsers(self):
        """Tambien observa el arranque y los lectores intermedios de PROBE y RUSE."""
        cases = [('LAB', (b'CHECK ok=1', b'LAB t0='), 'format'),
                 ('PROBE', (b'PROBE i=\xff',), 'format'),
                 ('RUSE', (*list(trailer(0))[:3], b'RUSE sf=5'), 'schema')]
        for tag, records, reason in cases:
            with self.subTest(tag=tag):
                _, _, error = self.compare(lambda: records, tag == 'LAB', records[-1], reason)
                self.assertIs(error[0], ValueError)
                self.assertIn(tag, error[1][0])

    def test_transport(self):
        """No oculta el CRC malo ni la ausencia de una o de ambas copias."""
        slots = balance.SLOTS
        for name, omitted, broken in [('completo', (), ()), ('crc', (), (0,)),
                                      ('sin_primera', (0,), ()), ('sin_segunda', (1,), ()),
                                      ('sin_ambas', (0, 1), ()), ('dos_crc', (), (0, 1))]:
            def records():
                for turn in range(2):
                    for index in range(slots):
                        if index or turn not in omitted:
                            yield packet(turn, index, index == 0 and turn in broken)
                yield from trailer(slots)

            with self.subTest(case=name):
                row, totals, error = self.compare(records)
                missing = len(omitted) + len(broken)
                self.assertEqual(row['transport']['damaged'], len(broken))
                self.assertEqual(sum(map(len, row['transport']['missing'])), missing)
                if missing == 2:
                    self.assertIs(error[0], ValueError)
                else:
                    self.assertIsNone(error)
                    self.assertEqual(totals['y1_packets'], 2 * slots - missing)
                    self.assertEqual(totals['y1_missing'], missing)

    def test_order(self):
        """Los errores fuera de decode_counters no son rechazos de formato."""
        for name, records in [('duplicado', (packet(0, 0), packet(0, 0))),
                              ('orden', (packet(0, 1), packet(0, 0))),
                              ('ronda', (packet(1, 0), packet(0, 0))),
                              ('pool', (line('POOL', scratch.POOL_FIELDS),))]:
            with self.subTest(case=name):
                _, _, error = self.compare(lambda: records)
                self.assertIs(error[0], ValueError)

    def test_local_observer(self):
        """Comprueba la identidad de la excepcion y el aislamiento entre reinicios."""
        original = cd.cb.decode_counters
        first, second = dict(mode=2), dict(mode=3)
        reader = balance.BalanceRecords(cd, first)
        balance.BalanceRecords(cd, second)
        self.assertIs(cd.cb.decode_counters, original)
        rejected = ValueError('Malformed MASK counters')

        def reject(line, tag, keys):
            raise rejected

        with self.assertRaises(ValueError) as caught:
            balance.CounterObserver(SimpleNamespace(decode_counters=reject), {}).decode_counters(
                b'MASK x=', 'MASK', {'x'})
        self.assertIs(caught.exception, rejected)
        for _ in range(2):
            with self.assertRaises(ValueError):
                reader.cb.decode_counters(b'MASK x=', 'MASK', {'x'})
        self.assertEqual(first['observer'], dict(format=2, schema=0, length=14, equals=2, non_ascii=0))
        self.assertFalse(any(second['observer'].values()))

    def test_plan_and_image(self):
        """Comprueba el veto de imagen con el punto de entrada de serie sustituido."""
        self.assertEqual((balance.ORDER, balance.INVERSE, balance.SLOTS), ('23232323', '00111100', 96))
        for name in ('configure', 'validate', 'report'):
            self.assertIs(getattr(balance, name), getattr(scratch, name))
        with patch.object(balance.follow_host, 'run') as run, patch.object(balance, 'configure'):
            with patch.object(Path, 'read_bytes', return_value=b'imagen incorrecta'):
                with self.assertRaisesRegex(ValueError, 'SHA256'):
                    balance.main(['OFFLINE', 'scratch.bin', 'sin_archivo.json'])
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
