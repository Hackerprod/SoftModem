# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba BOUNDARY en memoria con entradas sinteticas y sin abrir dispositivos."""
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
from itertools import count
import json
from pathlib import Path
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import balance_reader_test as base
import boundary_host as host
import fine_host
import phase_host
import trclose_host
import truth_host
import truth_reader_test as fixture

ZERO = b'BND begin=0 finish=0 ready=0'
FOUR = b'BND begin=15 finish=15 ready=1'
EIGHT = b'BND begin=31 finish=31 ready=1'
EXPECTED = dict(count=44, err=0, calls=3, cycles=198, peak=78, self=1, packets=22)


def records(index):
    """Alterna los dos tipos de alineacion con las mismas mediciones de TRUTH."""
    return fixture.session(index, [EIGHT if index % 2 else FOUR, *fixture.rounds(), fixture.END])


def partial(prefix, reader=host.BoundaryRecords):
    """Permite inspeccionar lo que se conserva aunque se rechace el cierre."""
    return base.replay(reader, [*prefix, *base.trailer(0)], False)


class BoundaryTests(unittest.TestCase):
    """Compara con el lector original y verifica ambos planes en orden fijo."""

    @classmethod
    def setUpClass(cls):
        host.configure()
        cls.rows = [fixture.replay(i, records(i), host.BoundaryRecords) for i in range(8)]

    def test_equivalence(self):
        """Conserva todos los grupos y contadores previos de cada reinicio."""
        for i, row in enumerate(self.rows):
            with self.subTest(index=i):
                prior = fixture.replay(i, fixture.session(i, [*fixture.rounds(), fixture.END]))
                self.assertEqual({k: v for k, v in row.items() if k not in ('boundary', 'closure')}, prior)
                flags = 31 if i % 2 else 15
                self.assertEqual(row['boundary'], dict(begin=flags, finish=flags, ready=1))
                self.assertEqual(row['closure'], EXPECTED)
                self.assertEqual(host.validate(row, i), truth_host.validate(prior, i))

    def test_empty_and_observer(self):
        """Conserva los errores anonimos de BALANCE y el caso sin barrido."""
        mask = base.mask()
        for candidate in (mask, mask[:-1] + b'\xff', mask + b' confirmed=0'):
            with self.subTest(valid=candidate == mask):
                lines = list(base.empty_session(candidate))
                lines.insert(3, fixture.EMPTY)
                original = base.replay(truth_host.TruthRecords, lines, True)
                lines.insert(3, ZERO)
                row, totals, error = base.replay(host.BoundaryRecords, lines, True)
                if candidate == mask:
                    self.assertEqual(host.validate(row, 0)['tr1_pairs'], 0)
                    with self.assertRaisesRegex(ValueError, 'sin barrido'):
                        host.audit_boundary(dict(row, boundary=self.rows[0]['boundary']))
                else:
                    self.assertIs(error[0], ValueError)
                    self.assertNotIn('mask', row)
                self.assertEqual(row.pop('boundary'), dict(begin=0, finish=0, ready=0))
                self.assertEqual(row.pop('closure'), dict(trclose_host.EXPECTED, err=0))
                self.assertEqual((row, totals, error), original)

    def test_wire(self):
        """Rechaza formatos no canonicos y cualquier BND omitido o desplazado."""
        for line in (b' ' + ZERO, ZERO + b' ', ZERO + b' otro=0', ZERO + b'\xff', ZERO[:-1],
                     ZERO + b'0', ZERO.replace(b'begin=0', b'begin=00'), ZERO.replace(b'=0', b'=-1'),
                     ZERO.replace(b'begin=0', b'begin=32'), ZERO[:-1] + b'2',
                     b'BND finish=0 begin=0 ready=0', b'BND begin=0 begin=0 ready=0'):
            with self.subTest(line=line):
                row, _, error = partial([line, fixture.EMPTY])
                self.assertIs(error[0], ValueError)
                self.assertNotIn('boundary', row)
        p = fixture.rounds()
        for case in ([fixture.EMPTY], [fixture.EMPTY, ZERO], [ZERO, ZERO, fixture.EMPTY],
                     [ZERO, b'OTRO', fixture.EMPTY], [p[0], FOUR, *p[1:], fixture.END],
                     [*p, fixture.END, EIGHT], [FOUR, p[0], EIGHT], [FOUR, fixture.tr1(1, 0, corrupt=True)]):
            with self.subTest(size=len(case)):
                row, _, error = partial(case)
                self.assertIs(error[0], ValueError)
                self.assertFalse(any(row['observer'].values()))

    def test_rejected_closure(self):
        """Guarda el cierre valido antes del veto y nunca la linea defectuosa."""
        p = fixture.rounds()
        for prefix, expected in (
                ([fixture.EMPTY.replace(b'err=0', b'err=1')], trclose_host.EXPECTED),
                ([*p[:-1], fixture.END], dict(EXPECTED, packets=21)),
                ([*p, fixture.END[:-1] + b'0'], dict(EXPECTED, self=0)),
                ([*p, fixture.END.replace(b'198', b'18446744073709551615')], dict(EXPECTED, cycles=2**64-1)),
                ([fixture.EMPTY.replace(b'err=0', b'err=4294967296')], None),
                ([fixture.EMPTY.replace(b'cycles=0', b'cycles=18446744073709551616')], None),
                ([fixture.EMPTY + b' privado=0'], None)):
            with self.subTest(expected=expected):
                original = partial(prefix, trclose_host.ClosureRecords)
                row, counts, error = partial([b'BND begin=13 finish=15 ready=0', *prefix])
                self.assertIs(error[0], ValueError)
                self.assertEqual(row.get('closure'), expected)
                self.assertNotIn('truth', row)
                self.assertNotIn('privado', json.dumps(row))
                self.assertEqual(row.pop('boundary'), dict(begin=13, finish=15, ready=0))
                self.assertEqual((row, counts, error), original)

    def test_saved(self):
        """Exige coincidencia numerica exacta incluso para ceros y unos booleanos."""
        for group, changes in (
                ('boundary', dict(begin=31, finish=31, ready=0)),
                ('boundary', dict(begin=7, finish=7)), ('boundary', dict(finish=31)),
                ('boundary', dict(ready=True)), ('boundary', dict(extra=0)),
                ('closure', dict(packets=21)), ('closure', dict(err=False)),
                ('closure', dict(cycles=199)), ('closure', dict(extra=0))):
            row = deepcopy(self.rows[0])
            row[group].update(changes)
            with self.subTest(group=group, changes=changes), self.assertRaises(ValueError):
                host.audit_boundary(row)
        for key in ('closure', 'boundary', 'truth'):
            row = self.rows[0].copy()
            del row[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                host.audit_boundary(row)
        row = deepcopy(self.rows[0])
        row['truth']['packets'].pop()
        row['closure']['packets'] -= 1
        with self.assertRaisesRegex(ValueError, 'barrido BND'):
            host.audit_boundary(row)

    def test_capture_plans(self):
        """Ejercita las inversiones reales con el transporte y el reloj sustituidos."""
        def simulate(port, image, out, order):
            self.assertEqual((truth_host.ORDER, truth_host.INVERSE), ('23232323', '00111100'))
            self.assertEqual(order, '23' if out == 'boundarycheck.json' else '23232323')
            for i, mode in enumerate(order):
                row = dict(index=i+1, mode=int(mode), trace=[], ph=[], status='started')
                clock = SimpleNamespace(monotonic=count(time.monotonic(), 0.1).__next__, sleep=lambda n: None)
                with base.SyntheticStream(b'\r\n'.join(records(i)) + b'\r\n') as stream, \
                        patch.object(phase_host, 'time', clock):
                    phase_host.session(stream, row, base.cd)
                self.assertEqual(row, self.rows[i])
            return len(order)

        with patch.object(phase_host, 'run', side_effect=simulate) as run, \
                patch.object(host, 'IMAGE') as local, patch.object(Path, 'read_bytes') as binary:
            local.read_bytes.return_value = b'prueba'
            binary.return_value = b'otra'
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['OFFLINE', 'otra.bin', 'boundarycheck.json'])
            binary.return_value = b'prueba'
            with self.assertRaises(ValueError):
                host.main(['OFFLINE', 'boundary.bin', 'otra.json'])
            run.assert_not_called()
            for name, size in (('boundarycheck.json', 2), ('boundary.json', 8)):
                self.assertEqual(host.main(['OFFLINE', 'boundary.bin', name]), size)
                self.assertEqual((fine_host.ORDER, fine_host.INVERSE), ('23232323', '00111100'))

    def test_audit(self):
        """Mantiene los denominadores y separa el exceso de un ciclo de la integridad."""
        digest = hashlib.sha256(b'prueba').hexdigest()
        with patch.object(host, 'IMAGE') as local, patch.object(Path, 'read_text') as read, \
                patch.object(fine_host, 'run') as run, redirect_stdout(StringIO()) as output:
            local.read_bytes.return_value = b'prueba'
            for name, order in (('boundarycheck.json', '23'), ('boundary.json', '23232323')):
                size = len(order)
                data = dict(order=order, sha256=digest, sessions=self.rows[:size])
                read.return_value = json.dumps(data)
                self.assertEqual(host.main([name]), 0)
                self.assertIn(f'sobre 40 ms {size}/{95*size}', output.getvalue())
                self.assertIn(f"'tr1_packets': {22*size}", output.getvalue())
                read.return_value = json.dumps(dict(data, sessions=self.rows[:size-1]))
                self.assertEqual(host.main([name]), 1)
            read.return_value = json.dumps(dict(data, sha256='0'*64))
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['otra.json'])
            read.return_value = json.dumps(data)
            with self.assertRaises(ValueError):
                host.main(['boundarycheck.json'])
            read.return_value = '{"order": "23", "order": "23"}'
            with self.assertRaisesRegex(ValueError, 'duplicado'):
                host.main(['otra.json'])
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
