# SPDX-License-Identifier: AGPL-3.0-or-later
"""Prueba en memoria la lectura continua y los limites de CONFIRMHOLD."""
from collections import Counter
from contextlib import redirect_stdout
from copy import deepcopy
import hashlib
from io import StringIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import balance_reader_test as base
import confirmhold_host as host
import confirmhold_metrics as metrics
import fine_host
import phase_host
import probe_host
import span_wire
import tone_reader_test as prior
import truth_reader_test as wire

BINARY = b'imagen de prueba CONFIRMHOLD'
DIGEST = hashlib.sha256(BINARY).hexdigest()
LIMIT = 9600000


def records(index, accepted=None, grants=None, used=None, times=None, steps=None, offsets=None, final=()):
    """Construye dos rondas de cuatro patrones de parejas y sus contadores independientes."""
    mode = index % 2
    slots = range(104)
    grants = {i for i in slots if i % 8 != 6} if grants is None else set(grants)
    accepted = {i for i in grants if i % 8 in (0, 3, 7)} if accepted is None else set(accepted)
    crc = accepted | set(final)
    if used is None:
        used = {i for i in grants if i % 2 and i-1 in grants and i-1 not in crc}
    dt = [0] + [(times or {}).get(i, LIMIT) for i in range(1, 104)]
    step = [0] + [(steps or {}).get(i, 2) for i in range(1, 104)]
    n = len(grants.intersection(range(8)))
    empty = list(base.empty_session(base.mask()))
    yield from empty[:3]
    for bank in (0, 1):
        for phase in (0, 20):
            yield base.line('PROBE', probe_host.PROBE, i=bank, sf=5*(mode ^ bank), phase=phase,
                            step=2*(bank+1)+(mode ^ bank), ok=1, ticks=2, peak=500000, hit=1, n=408)
    for version in (3, 131):
        for i in slots:
            active, grant = int(i >= 8), int(i in grants)
            phase = 2 * mode + 4 * (i % 2)
            rv = (0, 2, 3, 1)[phase // 2] if grant else -1
            ph = mode | 14 | grant << 4 | int(i in crc) << 5 | int(i in accepted) << 6
            join = 1 | int(i in used) << 1 | grant << 2 | int(i in accepted) << 3 | active << 4
            fields = [version, i, ph, step[i], phase, rv, (offsets or {}).get(i, index+1), 0, dt[i], join]
            fields.extend([1, 2, 2, 80, 224, 288, 100, 200, 0, 0, 300, 0, 0] if grant else [0]*13)
            fields.extend([0, active*n, 0])
            fields.extend([active, active*grant, 0, 224*grant, 288*grant, 51*grant, 152*grant,
                           353*grant, 8*grant, 0])
            parity = ((i-8)//4 % 2) ^ ((i-8)//8 % 2) ^ mode if active else 0
            flags = active | (active*grant << 1) | (parity << 2) | (active*grant << 4)
            fields.extend([400, 454, 500, 555, 600, 2, 556] if active and grant else [0]*7)
            fields.append(flags)
            fields.extend([6, 4, 2, 0, 8, 8] if active and grant else [0]*6)
            yield wire.packet(b'Y1', span_wire.BODY.pack(*fields))

    g, passed = len(grants), len(crc)
    failed = g - passed
    counters = {
        'Y1END': dict(count=104),
        'POOL': dict(calls=1, got=3, freed=3, bytes=2400, ready=1, setup=10, close=15),
        'BANK': dict(n=104, ok=104, put=312, get=312, clear=104, save=1, load=2, wipe=3),
        'RUSE': dict(calls=104, active=104, want2=104, want3=104, used2=104, used3=104),
        'GRID': dict(links=103, skips=sum(step)-103, mhz=240),
        'MASK': dict(m1_0=104, m0_0=104-g, m0_2=g, a00=104-g, a22=g, b22=passed),
        'BATCH': dict(only=1, pos=g, new=123),
        'HYP': dict(inferred0=104-g, inferred2=g),
        'FULL': dict(status0=len(accepted), g0=104-g, g2=g),
        'SI': dict(si_pairs=104, si_cap=104, si_attempts=104, grants=g, si_crc=passed),
        'DUAL': dict(one=step.count(1), two=step.count(2), later=sum(v > 2 for v in step),
                     count=103, above=sum(t > LIMIT for t in dt), min=min(dt[1:]), max=max(dt), total=sum(dt)),
        'SCHED': dict(plan=2),
        'GAP': dict(g=g, x=failed, i1=passed, ap=512*passed, ae=512*passed, xp=512*failed, xe=512*failed),
        'MIB': dict(direct=1, matches=1, age_ms=5*(2+mode), probe2_ms=5*(5-mode), probes40=2, hits40=2)
    }
    for original in empty[3:]:
        tag, *tokens = original.decode('ascii').split()
        fields = {k: int(v) for k, v in (token.split('=') for token in tokens)}
        fields.update(counters.get(tag, {}))
        yield base.line(tag, list(fields), **fields)


def replay(index, lines, reader=host.ConfirmHoldRecords):
    """Los cuatro reinicios continuos tienen inversion cero en el simulador local."""
    with host.configure():
        row = wire.replay(index % 2, lines, reader)
    row['index'] = index + 1
    return row


def synthetic(index, accepted=None, grants=None, used=None, times=None, steps=None, offsets=None, final=()):
    """Devuelve un reinicio con los indices de PH absolutos desde cero."""
    return replay(index, records(index, accepted, grants, used, times, steps, offsets, final))


def change(row, i, field, value):
    """Recalcula el CRC de ambas copias para comprobar el veto semantico de cada campo."""
    sweep = span_wire.Sweep(104)
    for pos, packet in enumerate(row['transport']['packets']):
        raw = packet.encode('ascii')
        if pos % 104 == i:
            values = list(span_wire.decode(raw))
            values[field] = value
            raw = wire.packet(b'Y1', span_wire.BODY.pack(*values))[3:]
        sweep.add(raw)
    row.update(sweep.finish(104, 0), transport=sweep.transport)


class HoldTests(unittest.TestCase):
    """Separa vetos de integridad, tiempo y continuidad sin abrir archivos ni puertos."""

    @classmethod
    def setUpClass(cls):
        cls.rows = [synthetic(i) for i in range(4)]
        cls.data = dict(order='2323', sha256=DIGEST, sessions=cls.rows)
        with host.configure(host.prior):
            cls.control = dict(order='23', sha256=prior.DIGEST,
                               sessions=[prior.synthetic(i, True) for i in range(2)])
            cls.selection = dict(order='23232323', sha256=prior.DIGEST,
                                 sessions=[prior.synthetic(i) for i in range(8)])

    def test_reader(self):
        """El observador conserva todas las posiciones y el orden de SCRATCHHOLD."""
        for i, row in enumerate(self.rows):
            previous = replay(i, records(i), host.base.ScratchHoldRecords)
            self.assertEqual(previous, {k: v for k, v in row.items() if k != 'observer'})
            with redirect_stdout(StringIO()) as captured:
                coverage = metrics.validate(row, i)
            self.assertFalse(captured.getvalue())
            self.assertEqual(coverage, Counter(Y1=208, PROBE=4, SF5=104, SF6=104, pares=48))
            self.assertEqual(Counter(z['parity'] for z in row['span'][8::2]), {0: 24, 1: 24})
            self.assertEqual(metrics.pairs(row), Counter(previstas=48, acierto=36, primera=12,
                             solo_segunda=12, rescate=12, ambas=0, fallida=12, sumas=24,
                             fiables=84, ausentes=12))
        with self.assertRaises(ValueError):
            host.validate(self.rows[0], 2)
        for tag in (b'TR1END count=0', b'BND begin=0'):
            lines = list(records(0))
            lines.insert(3, tag)
            with self.assertRaisesRegex(ValueError, 'ajeno'):
                replay(0, lines)

    def test_transport(self):
        """Ni la otra copia ni la reconstruccion permiten ignorar un paquete perdido."""
        rows = list(records(0))
        pos = next(i for i, line in enumerate(rows) if line.startswith(b'Y1 '))
        for turn in range(2):
            i = pos + 104*turn
            for damage in (True, False):
                lines = rows.copy()
                if damage:
                    lines[i] = base.packet(turn, 0, corrupt=True)
                else:
                    lines.pop(i)
                row = replay(0, lines)
                self.assertEqual(row['transport']['missing'][turn], [0])
                with self.assertRaisesRegex(ValueError, 'Y1'):
                    host.validate(row, 0)
        for a, b in ((0, 1), (103, 104), (206, 207)):
            lines = rows.copy()
            lines[pos+a], lines[pos+b] = lines[pos+b], lines[pos+a]
            with self.assertRaisesRegex(ValueError, 'Y1'):
                replay(0, lines)
        for replacement in (rows[pos], base.packet(1, 1)):
            lines = rows.copy()
            lines[pos+105] = replacement
            with self.assertRaises(ValueError):
                replay(0, lines)

    def test_vetoes(self):
        """Los contadores y el veto de SF6 se contrastan aun con lecturas suficientes."""
        for group, field, value in (
                ('observer', 'length', 1), ('transport', 'damaged', 1), ('pool', 'got', 2),
                ('pool', 'freed', 2), ('pool', 'ready', 0), ('pool', 'bytes', 7200),
                ('bank', 'get', 311), ('bank', 'clear', 103), ('bank', 'wipe', 0),
                ('bank', 'bad', 1), ('batch', 'fallback', 1), ('batch', 'd6', 1),
                ('batch', 'pos', 1), ('mask', 'm1_1', 1), ('mask', 'm1_0', 103),
                ('mask', 'a22', 92), ('mask', 'b22', 4), ('mask', 'a10', True),
                ('mask', 'm0_1', 1), ('mask', 'extra', 0), ('hyp', 'inferred0', 14),
                ('hyp', 'uncertain', 1), ('grid', 'mhz', 239), ('dual', 'above', 1),
                ('si', 'si_errors', 1), ('full', 'conflict0', 1), ('mib', 'decode_errors', 1),
                ('si', 'si_attempts', 103), ('si', 'si_pairs', 104.0), ('full', 'g2', 92)):
            row = deepcopy(self.rows[0])
            row[group][field] = value
            with self.subTest(group=group, field=field), self.assertRaises(ValueError):
                host.validate(row, 0)
        for group, field, value in (('probe', 'alt', 250000), ('probe', 'err', 1), ('ruse', 'active', 103),
                                    ('ruse', 'fail', 1), ('span', 'done', 1), ('smt', 'b', 1),
                                    ('ph', 'veto', 1), ('join', 'trust', False)):
            row = deepcopy(self.rows[0])
            row[group][0][field] = value
            with self.subTest(group=group, field=field), self.assertRaises(ValueError):
                host.validate(row, 0)
        row = deepcopy(self.rows[0])
        row['probe'][0].update(strong=1, norm=1, sss=500000, lag=100, same=1, half=0)
        with self.assertRaisesRegex(ValueError, 'veto PROBE'):
            host.validate(row, 0)

    def test_coherent_but_wrong(self):
        """Se alteran ambos Y1 con CRC correcto para aislar los controles de las sumas."""
        for i, field, value in ((0, 43, 1), (0, 26, 1), (8, 43, 16), (8, 43, 23),
                                (8, 27, 0), (8, 9, 31), (10, 9, 17), (11, 9, 27),
                                (10, 5, 3), (11, 5, 0), (10, 4, -1), (11, 4, 6),
                                (11, 13, 88), (13, 13, 88), (3, 13, 88), (101, 13, 88)):
            row = deepcopy(self.rows[0])
            change(row, i, field, value)
            self.assertEqual(span_wire.audit_transport(row, 104)['y1_packets'], 208)
            with self.subTest(i=i, field=field), self.assertRaises(ValueError):
                host.validate(row, 0)
        for row in (synthetic(0, used={15}), synthetic(0, used={9}), synthetic(0, steps={13: 6})):
            with self.assertRaises(ValueError):
                host.validate(row, 0)
        # Cambiar K entre dos lecturas sin suma no invalida la pareja.
        row = deepcopy(self.rows[0])
        change(row, 9, 13, 88)
        host.validate(row, 0)

    def test_final_veto(self):
        """Una lectura con CRC pero sin aceptacion puede diagnosticarse sin eliminar su veto."""
        row = synthetic(0, final={12})
        self.assertEqual(host.diagnostic(row, 0)['pares'], 48)
        self.assertEqual(row['ph'][12]['crc'], 1)
        self.assertEqual(row['join'][12]['accepted'], 0)
        with self.assertRaisesRegex(ValueError, 'CRC'):
            host.validate(row, 0)
        row['mask']['m1_1'] = 1
        with self.assertRaises(ValueError):
            host.diagnostic(row, 0)

    def test_timing(self):
        """La malla y los ocho primeros intervalos nunca sustituyen a un intervalo B."""
        row = synthetic(0, times={1: LIMIT+7, 8: LIMIT+1}, steps={8: 6})
        startup, transition, internal = metrics.intervals(row['ph'])
        self.assertEqual(tuple(map(len, (startup, transition, internal))), (7, 1, 95))
        self.assertFalse(startup[0].valid or transition[0].valid)
        self.assertTrue(all(t.valid for t in internal))
        self.assertTrue(self.verdict(row))
        for i in (9, 103):
            row = synthetic(0, times={i: LIMIT+1}, offsets={i: 0})
            t = metrics.intervals(row['ph'])[2][i-9]
            self.assertEqual(t.grid, LIMIT)
            self.assertFalse(t.valid)
            self.assertFalse(self.verdict(row))
            self.assertIn('379/380', self.output)
            self.assertIn('Integridad CONFIRMHOLD PASS 4/4', self.output)
        self.assertFalse(self.verdict(synthetic(0, steps={16: 6})))
        for step, dt in ((2, 0), (2, -1), (2, LIMIT+1), (1, LIMIT), (2, 1.0), (2.0, 1)):
            self.assertFalse(metrics.Interval(step, dt, LIMIT).valid)

    def test_windows(self):
        """Una racha de ocho puede cruzar bloques y una de nueve los veta aun cubiertos."""
        for start, length, covered, passed in ((0, 8, False, False), (0, 9, False, False),
                (4, 8, True, True), (4, 9, True, False), (88, 8, False, False), (87, 9, False, False),
                (89, 7, True, True), (0, 96, False, False), (0, 0, True, True)):
            hits = [int(not start <= i < start+length) for i in range(96)]
            w = metrics.continuity(hits)
            self.assertEqual((len(w.fixed), len(w.moving), w.longest, w.covered, w.passed),
                             (12, 89, length, covered, passed))
            self.assertEqual(w.moving.count(0), max(length-7, 0))
            accepted = {i+8 for i, h in enumerate(hits) if h}
            self.assertEqual(self.verdict(synthetic(0, grants=range(104), accepted=accepted)), passed)
        self.assertFalse(self.verdict(synthetic(0, grants=(), accepted=())))
        with self.assertRaises(ValueError):
            metrics.continuity([1]*95)

    def verdict(self, row):
        """Solo varia el primer reinicio para aislar un limite en la decision conjunta."""
        data = self.data | {'sessions': [row, *self.rows[1:]]}
        with redirect_stdout(StringIO()) as out:
            passed = metrics.audit(data, set())
        self.output = out.getvalue()
        return passed

    def test_series(self):
        """Los cuatro intentos conservan su posicion y ningun barrido puede sustituir a otro."""
        with patch.object(host, 'IMAGE') as image, patch.object(host, 'selection'), \
                patch.object(metrics, 'read_json') as read, redirect_stdout(StringIO()) as out:
            image.read_bytes.return_value = BINARY

            def process(data, control=None):
                read.side_effect = [control or self.control, self.selection, data]
                return metrics.report(host.SERIES)

            self.assertTrue(process(self.data))
            for fragment in ('Y1 832/832', 'SF5 416/416', 'SF6 416/416', 'PROBE 16/16', 'pares 192/192',
                             '28/28', '4/4', '380/380', '48/48', '356/356', 'CONFIRMHOLD PASS'):
                self.assertIn(fragment, out.getvalue())
            self.assertFalse(process(self.data | {'sessions': self.rows[:3]}))
            self.assertIn('sesion 4 FAIL sin iniciar', out.getvalue())
            self.assertFalse(process(self.data | {'sessions': [self.rows[0], {}, *self.rows[2:]]}))
            self.assertIn('sesion 2 FAIL reinicio incompleto', out.getvalue())
            recycled = self.rows[0] | {'index': 3, 'seconds': 55}
            data = self.data | {'sessions': [*self.rows[:2], recycled, self.rows[3]]}
            self.assertFalse(process(data))
            self.assertIn('sesion 3 FAIL barrido Y1 ya utilizado', out.getvalue())
            read.side_effect = [self.control, self.selection, data]
            with self.assertRaisesRegex(ValueError, 'ya utilizado'):
                metrics.load(host.SERIES)
            previous = {'sessions': [{'transport': {'packets': self.rows[1]['transport']['packets'][:96]}}]}
            self.assertFalse(process(self.data, previous))
            self.assertIn('sesion 2 FAIL barrido Y1 ya utilizado', out.getvalue())
            for changes in ({'order': '2332'}, {'sha256': '0'*64}, {'sessions': self.rows*2}):
                with self.assertRaises(ValueError):
                    process(self.data | changes)

    def test_isolation(self):
        """Ejecuta el control y la seleccion reales en memoria dentro del calendario de 104."""
        original = (fine_host.ORDER, fine_host.INVERSE, phase_host.schedule)
        with patch.object(host, 'IMAGE') as image, patch.object(host.prior, 'IMAGE') as old, \
                patch.object(Path, 'read_text') as read, redirect_stdout(StringIO()):
            image.read_bytes.return_value = BINARY
            old.read_bytes.return_value = prior.BINARY
            files = [json.dumps(d) for d in (self.control, self.selection)]
            read.side_effect = [*files, *files, json.dumps(self.data)]
            with host.configure():
                self.assertTrue(metrics.report(host.SERIES))
                self.assertEqual((fine_host.ORDER, fine_host.INVERSE, len(phase_host.schedule(2))),
                                 ('2323', '0000', 104))
                read.side_effect = [json.dumps(self.control | {'sessions': []})]
                with self.assertRaisesRegex(ValueError, 'seleccion CONFIRM'):
                    host.selection(host.SERIES)
                self.assertEqual(len(phase_host.schedule(2)), 104)
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE, phase_host.schedule), original)
            read.side_effect = [*files, *files, '{"order":"2323","order":"2323"}']
            with self.assertRaisesRegex(ValueError, 'duplicado'):
                metrics.report(host.SERIES)
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE, phase_host.schedule), original)

    def test_entry(self):
        """Ninguna imagen o seleccion erronea alcanza el sustituto de FOLLOW."""
        def simulate(port, image, out, reader, validator, reporter):
            self.assertIs(reader, host.ConfirmHoldRecords)
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE, len(phase_host.schedule(3))),
                             ('2323', '0000', 104))
            self.assertEqual(validator(self.rows[3], 3)['Y1'], 208)
            return 0

        original = (fine_host.ORDER, fine_host.INVERSE, phase_host.schedule)
        args = ['OFFLINE', 'confirmhold.bin', host.SERIES]
        with patch.object(host.follow_host, 'run', side_effect=simulate) as run, \
                patch.object(host, 'IMAGE') as image, patch.object(Path, 'read_bytes') as binary, \
                patch.object(host.confirm_metrics, 'report') as selection:
            image.read_bytes.return_value = BINARY
            binary.return_value = b'otra imagen'
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(args)
            binary.return_value = BINARY
            with self.assertRaisesRegex(ValueError, 'salida'):
                host.main([*args[:2], 'otra.json'])
            selection.assert_not_called()
            selection.return_value = False
            with self.assertRaisesRegex(ValueError, 'seleccion CONFIRM'):
                host.main(args)
            run.assert_not_called()
            selection.return_value = True
            self.assertEqual(host.main(args), 0)
            run.assert_called_once()
            selection.assert_called_with(Path('confirm.json'))
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE, phase_host.schedule), original)

    def test_empty_suite(self):
        """Un archivo de pruebas vacio no puede devolver una autoprueba satisfactoria."""
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            with self.assertRaisesRegex(ValueError, 'sin pruebas'):
                metrics.self_test()


if __name__ == '__main__':
    unittest.main()
