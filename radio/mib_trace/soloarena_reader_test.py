# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas locales del transporte y del criterio de admision sin imagen ni dispositivo."""
import base64
from contextlib import contextmanager, redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import zlib

import fine_host
import phase_host
import solo_host
import solo_metrics
import solo_quality
import solo_reader_test as previous
from solo_reader_test import BINARY, DIGEST, alter, body, old, records as original_records, replay
import soloarena_host as host
import soloarena_metrics as metrics
import soloarena_quality as quality
import soloarena_wire as wire
from truth_metrics import LIMIT


def records(index, *, transition=24, **kwargs):
    """Genera las dos copias con los generadores originales y el nuevo encabezado independiente."""
    lines = original_records(index, **kwargs)
    for pos, line in enumerate(lines):
        if line.startswith(b'SO1 '):
            raw = bytearray(base64.b64decode(line[4:])[:-4])
            raw[0] = {2: 3, 130: 131}[raw[0]]
            raw[3] = sum(1 << k for k in range(6) if 6*raw[1]+k < transition and raw[8+4*k])
            lines[pos] = b'SO1 ' + body(raw)
    return lines


def synthetic(index, **kwargs):
    """Pasa los dos envios por el lector usado en la recogida."""
    return replay(index, records(index, **kwargs))


def edit(row, group, byte, value, turns=(0, 1)):
    """Edita el cuerpo y vuelve a calcular el CRC para probar controles semanticos."""
    entries = row['solo']['packets']
    for turn in turns:
        pos = group + 8*turn
        raw = bytearray(base64.b64decode(entries[pos])[:-4])
        raw[byte] = value
        entries[pos] = body(raw).decode('ascii')


def mask(row, j, active=True, turns=(0, 1)):
    """Mueve un solo bit en las copias seleccionadas."""
    group, bit = divmod(j, 6)
    value = base64.b64decode(row['solo']['packets'][group])[3]
    edit(row, group, 3, value | 1 << bit if active else value & ~(1 << bit), turns)


def fault(row, j, cause, primary, shadow):
    """Codifica un rechazo de la placa sin asignarle una duracion."""
    mask(row, j, False)
    alter(row, j, 0x8A, cause | primary << 8 | shadow << 16)
    row['solo']['err'] += 1


def relink(row, i):
    """Recalcula solo el enlace del grupo de PH modificado sin alterar la mascara."""
    if i < 8:
        return
    group = (i-8)//12
    start = 8+12*group
    payload = b''.join(base64.b64decode(t)[:101] for t in row['transport']['packets'][start:start+12])
    for offset, octet in enumerate(zlib.crc32(payload).to_bytes(4, 'little'), 4):
        edit(row, group, offset, octet)


def change_y1(row, i, field, value):
    """Permite probar cambios en la lectura primaria con enlaces coherentes."""
    old.change(row, i, field, value)
    relink(row, i)


def improve(row, j):
    """Reduce las tres dispersiones y eleva las tres coherencias de la segunda lectura."""
    i = 9 + 2*j
    for field, value in ((31, 50), (32, 151), (33, 354), (37, 455), (39, 556), (42, 555)):
        old.change(row, i, field, value)
    relink(row, i)


def previous_control():
    """El control anterior aporta dos barridos reservados aunque fuese rechazado."""
    rows = [replay(i, original_records(i, salt=50)) for i in range(2)]
    for row in rows:
        row.update(status='fallo')
        row['solo'].update(err=1)
    return dict(order='23', sha256=DIGEST, sessions=rows)


def documents():
    """Cada bloque tiene un desplazamiento propio para distinguir sesiones sinteticas."""
    files = {name: dict(order=order, sha256=DIGEST,
                        sessions=[synthetic(i, salt=10*n) for i in range(len(order))])
             for n, (name, order) in enumerate(host.OUTPUTS.items())}
    files[solo_host.CONTROL] = previous_control()
    return files


@contextmanager
def in_memory(files):
    """Usa exclusivamente los archivos de prueba y la imagen simulada."""
    def read(path, encoding):
        value = files[path.name]
        return value if isinstance(value, str) else json.dumps(value)

    with patch.object(Path, 'read_text', read), patch.object(Path, 'read_bytes', return_value=BINARY), \
            patch.object(Path, 'exists', lambda path: path.name in files):
        yield


class PreviouslyRequired(unittest.TestCase):
    """Repite los vetos de SOLO con el transporte nuevo y sin modificar las pruebas originales."""

    @classmethod
    def setUpClass(cls):
        cls.rows = [synthetic(i) for i in (0, 1)]

    def setUp(self):
        self.enterContext(patch.multiple(previous, records=records, synthetic=synthetic,
                                         host=host, metrics=metrics, change_y1=change_y1))

    test_envelope = previous.SoloTests.test_envelope
    test_transport = previous.SoloTests.test_transport
    test_link_version = previous.SoloTests.test_link_version
    test_flags_and_latency = previous.SoloTests.test_flags_and_latency
    test_assignments = previous.SoloTests.test_assignments
    test_primary = previous.SoloTests.test_primary
    test_empty_suite = previous.SoloTests.test_empty_suite


class ArenaTests(unittest.TestCase):
    """Comprueba ambas reservas, los fallos, los denominadores y el aislamiento entre lectores."""

    @classmethod
    def setUpClass(cls):
        cls.files = documents()
        cls.row = cls.files[host.CONTROL]['sessions'][0]

    def test_origins(self):
        """El estado propio es permanente hasta el reinicio y la primera solicitud puede ser de ambos tipos."""
        for boundary in (0, 1, 3, 5, 6, 7, 23, 24, 25, 47, 48):
            row = synthetic(0, transition=boundary)
            stats = host.validate(row, 0)
            probes = host.diagnostic(row)
            self.assertEqual(len(probes), 48)
            self.assertEqual(set(row['solo']), {'packets', 'count', 'err'})
            self.assertEqual(stats['sombras'], 30)
            self.assertEqual(stats['sumas'], 18)
            for j, p in enumerate(probes):
                expected = (2 if j < boundary else 1) if p.state else 0
                self.assertEqual((p.primary, p.shadow), (expected, expected))
                self.assertEqual(p.cycles, 0x010203+j if p.state else None)
            for origin, key in ((1, 'propio'), (2, 'temporal')):
                items = [j for j, p in enumerate(probes) if p.primary == origin]
                controls = sum(j % 8 in (0, 2) for j in items)
                self.assertEqual(stats[key], len(items))
                self.assertEqual(stats['controles_' + key], controls)
                self.assertEqual(stats['identicos_' + key], controls)
                self.assertEqual(stats['sumas_' + key], len(items)-controls)
        for j in (0, 1, 2, 5, 6, 22, 46):
            row = synthetic(0, transition=48)
            mask(row, j, False)
            if j == 46:
                host.validate(row, 0)
            else:
                with self.subTest(j=j), self.assertRaisesRegex(ValueError, 'propio a temporal'):
                    host.validate(row, 0)

    def test_masks_and_versions(self):
        """Distingue los bits altos, ausencias y copias con CRC exterior correcto."""
        for group in range(8):
            for high in (64, 128):
                row = deepcopy(self.row)
                old_mask = base64.b64decode(row['solo']['packets'][group])[3]
                edit(row, group, 3, old_mask | high)
                with self.assertRaisesRegex(ValueError, 'bits altos'):
                    host.validate(row, 0)
        row = deepcopy(self.row)
        mask(row, 3)
        with self.assertRaisesRegex(ValueError, 'ausencia'):
            host.validate(row, 0)
        row = deepcopy(self.row)
        mask(row, 0, False, (1,))
        with self.assertRaisesRegex(ValueError, 'copias SO1'):
            host.validate(row, 0)
        for version in (1, 2, 4):
            row = synthetic(0, transition=0)
            for group in range(8):
                edit(row, group, 0, version, (0,))
                edit(row, group, 0, version+128, (1,))
            with self.assertRaisesRegex(ValueError, 'version'):
                host.validate(row, 0)

    def test_error_details(self):
        """Cada causa es visible con ambos origenes y queda fuera del contraste aun con cierre cero."""
        for cause in range(1, 14):
            for primary in range(3):
                for shadow in range(3):
                    row = deepcopy(self.row)
                    fault(row, 1, cause, primary, shadow)
                    p = host.diagnostic(row)[1]
                    self.assertEqual((p.cause, p.primary, p.shadow, p.cycles), (cause, primary, shadow, None))
                    with self.assertRaises(ValueError):
                        host.validate(row, 0)
                    row['solo']['err'] = 0
                    with self.assertRaises(ValueError):
                        host.validate(row, 0)
        for args in ((0, 1, 2), (14, 1, 2), (8, 3, 0), (8, 0, 3), (255, 255, 255)):
            row = deepcopy(self.row)
            fault(row, 1, *args)
            with self.assertRaisesRegex(ValueError, 'causa u origen'):
                host.diagnostic(row)
        row = deepcopy(self.row)
        fault(row, 1, 8, 2, 1)
        mask(row, 1)
        with self.assertRaisesRegex(ValueError, 'temporal marcado'):
            host.diagnostic(row)

    def test_diagnostic(self):
        """Un error de placa puede cambiar status. Se sigue exigiendo integridad del transporte."""
        row = deepcopy(self.row)
        fault(row, 1, 7, 2, 0)
        fault(row, 2, 8, 2, 1)
        row['status'] = 'SO1END o sonda con error'
        with redirect_stdout(StringIO()) as output:
            metrics.show_errors('sesion', row)
        self.assertIn('errores_0x8A 2', output.getvalue())
        self.assertIn('primaria temporal sombra sin_confirmar n 1', output.getvalue())
        self.assertIn('primaria temporal sombra propio n 1', output.getvalue())
        self.assertNotIn('ciclos', output.getvalue())
        self.assertNotIn(row['solo']['packets'][0], output.getvalue())
        with self.assertRaises(ValueError):
            host.validate(row, 0)
        for what in ('y1', 'so1', 'enlace'):
            corrupted = deepcopy(row)
            if what == 'y1':
                corrupted['transport']['packets'][104] = corrupted['transport']['packets'][0]
            elif what == 'so1':
                alter(corrupted, 2, cycles=8, turns=(1,))
            else:
                old.change(corrupted, 8, 6, 22)
            with self.subTest(what=what), self.assertRaises(ValueError):
                host.diagnostic(corrupted)

    def test_reports(self):
        """Desglosa reinicios y origines sin aplicar los objetivos fisicos al control."""
        with in_memory(self.files):
            for name in host.OUTPUTS:
                with redirect_stdout(StringIO()) as output:
                    self.assertTrue(metrics.report(name))
                self.assertIn('Integridad SOLOARENA PASS', output.getvalue())
                if name == host.CONTROL:
                    self.assertIn('206/206', output.getvalue())
                    self.assertNotIn('saldo', output.getvalue())
                else:
                    for data in ('Y1 832/832', 'SO1 64/64', '380/380', '48/48', '356/356', '28/28',
                                 'saldo 0/72', 'Recepcion y cadencia SOLOARENA PASS',
                                 'temporal activaciones 60 sumas 36 controles_identicos 24/24',
                                 'propio activaciones 60 sumas 36 controles_identicos 24/24'):
                        self.assertIn(data, output.getvalue())
        files = deepcopy(self.files)
        control = files[host.CONTROL]['sessions']
        control[0] = synthetic(0, grants=range(1, 104, 2), accepted=(), times={9: LIMIT+1})
        with in_memory(files), redirect_stdout(StringIO()) as output:
            self.assertTrue(metrics.report(host.CONTROL))
            self.assertIn('Objetivo 40 ms en B FAIL', output.getvalue())
            self.assertIn('Continuidad por reinicio FAIL', output.getvalue())
            self.assertTrue(metrics.report(host.SERIES[0]))
            control[0] = synthetic(0, steps={8: 6})
            self.assertFalse(metrics.report(host.CONTROL))
            with self.assertRaisesRegex(ValueError, 'control tecnico'):
                metrics.report(host.SERIES[0])

    def test_prior_sweeps(self):
        """Una sola ronda preservada del control fallido basta para impedir reutilizacion."""
        for name in host.OUTPUTS:
            files = deepcopy(self.files)
            old_row = files[solo_host.CONTROL]['sessions'][0]
            old_row['transport']['packets'] = old_row['transport']['packets'][104:]
            files[name]['sessions'][0] = synthetic(0, salt=50)
            with in_memory(files):
                self.assertIn('ya utilizado', metrics.read_series(name)[1][0])
                if name == host.CONTROL:
                    with self.assertRaisesRegex(ValueError, 'control tecnico'):
                        metrics.check_control(host.SERIES[0])
        files = deepcopy(self.files)
        short = deepcopy(files[host.CONTROL]['sessions'][0])
        short['transport']['packets'] = short['transport']['packets'][:96]
        files['confirmcheck.json'] = dict(sessions=[short])
        with in_memory(files):
            self.assertIn('ya utilizado', metrics.read_series(host.CONTROL)[1][0])
        files[solo_host.CONTROL]['sessions'].pop()
        with in_memory(files), self.assertRaisesRegex(ValueError, 'control SOLO anterior'):
            metrics.read_series(host.CONTROL)

    def test_order_and_duplicates(self):
        """B conserva su turno si A falla. B no invalida nunca una lectura anterior de A."""
        control, a, b = host.CONTROL, *host.SERIES
        for first, second in ((control, a), (control, b), (a, b), (a, a), (b, b)):
            files = deepcopy(self.files)
            prior = files[first]['sessions'][0]
            files[second]['sessions'][2] = prior | {'index': 3, 'seconds': 45}
            with in_memory(files):
                if first != second:
                    self.assertFalse(metrics.read_series(first)[1])
                self.assertEqual(metrics.read_series(second)[1], {2: 'barrido Y1 ya utilizado'})
        files = deepcopy(self.files)
        files[a]['sessions'] = [files[a]['sessions'][0], {}, files[a]['sessions'][2]]
        with in_memory(files), redirect_stdout(StringIO()) as output:
            self.assertFalse(metrics.report(a))
            self.assertIn('sin verificar 96', output.getvalue())
            self.assertIn('sesion 4 modo 3 FAIL sin iniciar', output.getvalue())
            self.assertTrue(metrics.report(b))

    def test_veto_and_restore(self):
        """Ante una excepcion no quedan activos los adaptadores de SOLOARENA."""
        originals = (solo_host.pairs, solo_metrics.host, solo_metrics.read_series,
                     solo_metrics.SLOTS, solo_quality.host, solo_quality.read_series)
        files = deepcopy(self.files)
        row = files[host.CONTROL]['sessions'][0]
        alter(row, 1, state=0x31)
        with self.assertRaisesRegex(ValueError, 'identidad'):
            host.validate(row, 0)
        with in_memory(files), redirect_stdout(StringIO()):
            with self.assertRaisesRegex(ValueError, 'control tecnico'):
                quality.report(host.SERIES)
            files[host.CONTROL] = '{"order":"23","order":"23"}'
            with self.assertRaisesRegex(ValueError, 'duplicado'):
                metrics.read_series(host.CONTROL)
        self.assertEqual(originals, (solo_host.pairs, solo_metrics.host, solo_metrics.read_series,
                                     solo_metrics.SLOTS, solo_quality.host, solo_quality.read_series))
        solo_host.validate(replay(0, original_records(0)), 0)
        with self.assertRaises(ValueError):
            solo_host.validate(self.row, 0)

    def test_entry(self):
        """Intercepta FOLLOW antes de cualquier acceso externo y comprueba las tres entradas."""
        original = fine_host.ORDER, fine_host.INVERSE, phase_host.schedule

        def run(port, image, out, reader, validate, report):
            order = host.OUTPUTS[out]
            self.assertEqual((fine_host.ORDER, fine_host.INVERSE), (order, '0'*len(order)))
            self.assertEqual(phase_host.schedule(3), [1]*104)
            self.assertIs(reader, host.SoloRecords)
            self.assertEqual(validate(self.row, 0)['SO1'], 16)
            self.assertIs(report, host.report)
            return 0

        files = self.files.copy()
        with in_memory(files), patch.object(host.follow_host, 'run', side_effect=run) as follow:
            for name in host.OUTPUTS:
                with self.assertRaisesRegex(ValueError, 'sustituir'):
                    host.main(['OFFLINE', host.IMAGE, name])
                saved = files.pop(name)
                self.assertEqual(host.main(['OFFLINE', host.IMAGE, name]), 0)
                files[name] = saved
                self.assertEqual((fine_host.ORDER, fine_host.INVERSE, phase_host.schedule), original)
            for image, name in (('solo.bin', host.CONTROL), ('otra/soloarena.bin', host.CONTROL),
                                (host.IMAGE, 'solocheck.json'), (host.IMAGE, 'otro.json')):
                with self.assertRaises(ValueError):
                    host.main(['OFFLINE', image, name])
            files.pop(host.SERIES[0])
            files[host.CONTROL] = files[host.CONTROL] | {'sha256': '0'*64}
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                host.main(['OFFLINE', host.IMAGE, host.SERIES[0]])
            self.assertEqual(follow.call_count, 3)


if __name__ == '__main__':
    unittest.main()
