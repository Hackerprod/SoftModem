# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de clasificacion y aritmetica GAIN sin imagen, puertos ni capturas."""
from contextlib import redirect_stdout
from dataclasses import replace
from fractions import Fraction as F
from io import StringIO
from itertools import product
from pathlib import Path
from types import ModuleType
import unittest
from unittest.mock import patch

import gain_host as host
import gain_metrics as reader
import gain_quality as q
import gain_wire as wire


KEY = (0, 0, 1, 3, 160, 2, 0)


def point(j, ok, r, key=KEY):
    """Punto de calculo sin trama con identica orientacion bruta en cada columna."""
    values = dict.fromkeys(q.FIELDS, 1)
    values['R'] = None if r is None else F(r)
    return q.Pair(j, key[-1], q.Reading(ok, key, values, 4, None), None, False)


def series(pairs):
    """Prepara una sesion de contraste sin invocar el lector fisico."""
    return q.Session('A/S1', 2, 0, 'U', pairs, False, q.stratify(pairs))


class Rankings(unittest.TestCase):
    """Oraculos independientes para los cruces, las medias y los umbrales."""

    def test_midranks(self):
        """Contrasta las ternas contra rangos medios sin formar cruces en el oraculo."""
        for col in product((-1, 0, 1), repeat=5):
            ordered = sorted(col)
            ranks = [F(2*ordered.index(v) + ordered.count(v) + 1, 2) for v in col[:2]]
            score = (sum(ranks)-3) / 6
            for field in q.FIELDS:
                expected = 1-score if field in ('D0B', 'D1B', 'D11B', 'L') else score
                counts = q.compare(field, col[:2], col[2:])
                self.assertEqual(counts.total, 6)
                self.assertEqual(counts.score, expected)
        self.assertEqual(q.compare('R', [None, 0], [0, None]), q.Crosses(0, 1, 0))
        self.assertIsNone(q.compare('R', [], [0]).score)

    def test_dimensions(self):
        """Cada coordenada de fase a paridad basta para separar dos primeras."""
        keys = [KEY, KEY] + [(*KEY[:i], KEY[i]+1, *KEY[i+1:]) for i in range(7)]
        s = series([point(j, j == 0, int(j == 0), k) for j, k in enumerate(keys)])
        self.assertEqual(len(s.strata), 8)
        self.assertEqual(sum(x.crosses['R'].total for x in s.strata), 1)
        self.assertEqual(s.evidence, q.Evidence(F(0), F(1)))
        self.assertIsNone(series(s.pairs[1:]).evidence)
        self.assertIsNone(series(s.pairs[:1] + s.pairs[2:]).evidence)

    def test_levels(self):
        """Estratos de dos y un cruces pesan igual. La mediana incluye los puros."""
        k1, k2 = (*KEY[:-1], 1), (*KEY[:-2], 3, 0)
        pairs = [point(0, True, 1), point(1, False, F(1, 2)), point(2, False, 1),
                 point(3, True, 0, k1), point(4, False, F(1, 4), k1),
                 point(5, False, 2, k2), point(6, False, 2, k2)]
        s = series(pairs)
        self.assertEqual(s.evidence, q.Evidence(F(1), F(3, 8)))
        other = series(pairs[:2])
        self.assertEqual(q.average(x.score('R') for x in (s, other)), F(11, 16))
        self.assertEqual(q.center([1, 2]), F(3, 2))
        self.assertIsNone(q.center([None]))
        self.assertIsNone(q.average([None]))

    def test_no_imputation(self):
        """R indefinida veta incluso fuera del estrato mixto sin borrar C o D."""
        pure = (*KEY[:-1], 1)
        base = [point(0, True, 1), point(1, False, 0)]
        for key, ok in product((KEY, pure), (True, False)):
            s = series(base + [point(2, ok, None, key)])
            self.assertIsNone(s.evidence)
            for field in q.FIELDS[1:]:
                self.assertEqual(s.score(field), F(1, 2))
        absent = q.Pair(2, 0, None, point(2, True, None).first, False)
        self.assertEqual(series(base + [absent]).evidence, q.Evidence(F(0), F(1)))

    def test_repetition(self):
        """Los dos limites son estrictos y se votan juntos en cada bloque."""
        tiny = F(1, 10**40)
        pass_both = q.Evidence(1-tiny, q.HALF+tiny)
        high_r = q.Evidence(F(1), F(1))
        tied = q.Evidence(F(0), q.HALF)
        low = q.Evidence(F(0), q.HALF-tiny)
        high = q.Evidence(F(0), F(1))
        full = [pass_both]*4
        cases = ((full, 'PASS'), ([high_r, *full[1:]], 'PASS'), ([tied, *full[1:]], 'PASS'),
                 ([high_r, tied, *full[2:]], 'FAIL'), ([low, high, pass_both, high], 'FAIL'),
                 ([high, pass_both, high, low], 'FAIL'), ([tied]*4, 'FAIL'),
                 ([high_r]*4, 'FAIL'), (full[:3], q.MISSING), ([None, *full[1:]], q.MISSING))
        for block, expected in cases:
            for blocks in ([block, full], [full, block]):
                self.assertEqual(q.repetition(blocks), expected)
        self.assertEqual(q.repetition([[tied]*4, [None]*4]), q.MISSING)
        with self.assertRaises(ValueError):
            q.repetition([full])
        with self.assertRaises(ValueError):
            q.repetition([[q.Evidence(F(0), 0.6)]*4, full])


def sample(mode=2, inv=0):
    """Prueba solo el analisis posterior al lector con desenlaces opuestos en U y W."""
    row = {k: [None]*8 for k in ('ph', 'join', 'qual', 'smt', 'span')}
    row.update(mode=mode, inv=inv, observations=[])
    for j in range(48):
        w = ('UWWU', 'WUUW')[inv][j % 4] == 'W'
        parity = int(j % 8 in (2, 3, 4, 5)) ^ (mode-2)
        for second in (0, 1):
            phase = 2*(mode-2) + 4*second
            ok = bool(second or j < 24)
            row['ph'].append(dict(phase=phase, rv={0: 0, 2: 2, 4: 3, 6: 1}[phase], grant=1))
            row['join'].append(dict(trust=1, accepted=int(ok), used=int(second and j >= 24)))
            row['qual'].append(dict(n0=768, n1=864, rb=1, nr=6, k=160, cfi=1, t01=1, d0=2, d1=3))
            row['smt'].append(dict(t01=4, d0=5, d1=6, zero=8 if w else 7))
            row['span'].append(dict(b=1, parity=parity, t23a=9, t23b=10, t11a=11, t11b=12, d11a=13, d11b=14))
            flags = wire.PRESENT | wire.DEFINED | wire.TAIL_U | wire.TAIL_PLUS
            if w:
                flags |= wire.PLAN | wire.APPLIED
            r = 1.5 if ok != w else 0.5
            row['observations'].append(wire.Observation(flags, 7, 3, 8, 1, 4, 2000, -8, 3., 2., r))
    return row


def omit(row, index):
    """Representa una ausencia sin retirar la pareja del calendario."""
    row['ph'][index+8]['grant'] = 0
    row['join'][index+8].update(trust=0, accepted=0, used=0)
    row['observations'][index] = None


def unpack(row):
    """El banco entrega los objetos ya interpretados sin simular el transporte."""
    return row['observations']


class ReadingTests(unittest.TestCase):
    """Asignacion, paridad, rutas y columnas del estimador aplicado."""

    def test_columns(self):
        """Usa T y D de B, proyeccion con signo y cociente exacto final sobre inicial."""
        row = sample()
        g = unpack(row)[0]
        x = q.measure(row, 8, g, False)
        self.assertEqual(x.key, (0, 0, 1, 6, 160, 1, 0))
        self.assertEqual(x.bits, 1632)
        self.assertEqual(tuple(x.values.values()), (F(3, 2), 2000, F(2, 3), 4, 10, 12, -8, 5, 6, 14, F(94, 17)))
        for bad in (None, g._replace(initial=0), g._replace(final=0), g._replace(zero_u=6)):
            with self.assertRaises(ValueError):
                q.measure(row, 8, bad, False)
        with self.assertRaises(ValueError):
            q.measure(row, 8, g, True)
        row['span'][8]['d11b'] = 0
        self.assertEqual(q.measure(row, 8, g._replace(r=0.), False).values['R'], F(0))
        undef = g._replace(r=None, flags=g.flags & ~wire.DEFINED)
        self.assertIsNone(q.measure(row, 8, undef, False).values['R'])
        omit(row, 0)
        self.assertIsNone(q.measure(row, 8, None, False))
        row['join'][8]['accepted'] = 1
        with self.assertRaises(ValueError):
            q.measure(row, 8, None, False)

    def test_halves(self):
        """Los empates y desacuerdos usan las dos mitades sin contar D11 dos veces."""
        row = sample()
        pairs = []
        for j, (d0, d1) in enumerate(((10, 10), (9, 11), (11, 9), (19, 2), (10, 10))):
            row['smt'][8].update(d0=d0, d1=d1)
            row['span'][8]['d11b'] = 100*j
            row['join'][8]['accepted'] = int(j == 0)
            x = q.measure(row, 8, unpack(row)[0], False)
            pairs.append(q.Pair(j, 0, x, None, False))
        s = series(pairs)
        self.assertEqual([x.first.values['L']-10 for x in pairs], [0, F(1, 17), F(-1, 17), 0, 0])
        self.assertEqual(s.score('L'), F(1, 2))
        self.assertEqual(s.score('D0B'), F(5, 8))
        self.assertEqual(s.score('D1B'), F(3, 8))
        with redirect_stdout(StringIO()) as output:
            q.halves('prueba', [s, series(pairs[1:])], 2)
        text = output.getvalue()
        self.assertIn('reinicios 1/2 sin_contraste', text)
        self.assertIn('cruces 4 empate_D0_o_D1 1 opuestos 3 D0_D1_L_favor_empate_contra 2/0/1 1/0/2 1/1/1', text)
        self.assertIn('L-D0B media_disponible -0.125 exacta -1/8', text)
        self.assertIn('L-D1B media_disponible 0.125 exacta 1/8', text)

    def test_shadow(self):
        """Distingue recortes de componentes de las banderas por lectura y de cola."""
        row = sample()
        a, b = unpack(row)[0], unpack(row)[2]
        b = b._replace(clip_u=0, flags=(b.flags & ~wire.TAIL_U) | wire.TAIL_W | wire.NULL_GAIN)
        totals = q.quantization([q.measure(row, 8, a, False), q.measure(row, 10, b, True)])
        self.assertEqual(totals, dict(E=3264, zero_u=14, zero_w=16, new=8, recovered=6,
                                     clip_u=3, clip_w=2, clipped_u=1, clipped_w=2, both=1,
                                     tail_u=1, tail_w=1, tail_both=0, tail_new=2, null=1, undefined=0))

    @patch.object(wire, 'unpack', unpack)
    def test_inversions(self):
        """Dos modos y dos inversiones conservan doce parejas de cada paridad por brazo."""
        for mode, inv in product((2, 3), (0, 1)):
            row = sample(mode, inv)
            sessions = q.analyze('A/S1', row)
            for arm, s in sessions.items():
                expected = [j for j in range(48) if ('UWWU', 'WUUW')[inv][j % 4] == arm]
                self.assertEqual([p.j for p in s.pairs], expected)
                self.assertEqual(sum(p.parity for p in s.pairs), 12)
                self.assertEqual(sum(p.used for p in s.pairs), 12)
                self.assertEqual(sum(p.direct for p in s.pairs), 12)
                self.assertTrue(s.perfect and s.whole)
                self.assertEqual(len(s.strata), 2)
                self.assertEqual(sum(x.crosses['R'].total for x in s.strata), 72)
                self.assertEqual(s.evidence, q.Evidence(F(1, 2), F(1)) if arm == 'U'
                                 else q.Evidence(F(3, 2), F(0)))
            self.assertTrue(all(not s.strata for s in q.analyze('control', row, True).values()))

    @patch.object(wire, 'unpack', unpack)
    def test_coverage(self):
        """Una ausencia inicial puede recuperarse sin suma y una doble cuenta como perdida."""
        row = sample()
        for index in (0, 6, 7, 9):
            omit(row, index)
        sessions = q.analyze('A/S1', row)
        self.assertFalse(sessions['U'].whole or sessions['U'].perfect or sessions['W'].whole)
        self.assertTrue(sessions['W'].perfect)
        with redirect_stdout(StringIO()) as output:
            q.coverage('prueba', [sessions['U']], 2)
        text = output.getvalue()
        self.assertIn('parejas 24 sin_verificar 24 ausencias_primera_segunda_ambas 2 2 1', text)
        self.assertIn('directas_recuperadas_perdidas 10 13 1 rescates_sola_suma 1 12', text)
        for route, n in (('todas', 44), ('primera_acierto', 10), ('primera_fallo', 12),
                         ('sola_acierto', 10), ('suma_acierto', 12)):
            self.assertIn(f'calidad prueba {route} fiables {n} ', text)

    @patch.object(wire, 'unpack', unpack)
    def test_reject_invalid(self):
        """El analisis rechaza una suma falsa, una paridad cambiada o un turno perdido."""
        for index in (8, 9):
            row = sample()
            row['join'][index]['used'] = 1
            with self.assertRaises(ValueError):
                q.analyze('A/S1', row)
        row = sample()
        row['span'][9]['parity'] ^= 1
        with self.assertRaises(ValueError):
            q.analyze('A/S1', row)
        row = sample()
        unpack(row).pop()
        with self.assertRaises(ValueError):
            q.analyze('A/S1', row)

    @patch.object(wire, 'unpack', unpack)
    def test_cells(self):
        """Solo la misma celda admite cruces de sesiones completas con sesiones con perdidas."""
        row = sample()
        a = q.analyze('A/S1', row)['U']
        omit(row, 0)
        omit(row, 1)
        b = q.analyze('A/S3', row)['U']
        with redirect_stdout(StringIO()) as output:
            q.whole_sessions('celda', [a, b])
        self.assertIn('sesiones celda reinicio completas_con_perdidas 1 1 comparaciones 1', output.getvalue())
        for wrong in (replace(b, mode=3), replace(b, name='B/S3'), replace(b, arm='W')):
            with self.assertRaises(ValueError):
                q.whole_sessions('error', [a, wrong])

    @patch.object(wire, 'unpack', unpack)
    def test_missing_session(self):
        """Todas las oportunidades persisten si faltan las 96 asignaciones del reinicio."""
        row = sample()
        complete = q.analyze('A/S1', row)
        for i in range(96):
            omit(row, i)
        empty = q.analyze('A/S3', row)
        with redirect_stdout(StringIO()) as output:
            q.summary('vacio', [empty], 1)
            q.whole_sessions('celda', [complete['U'], empty['U']])
        text = output.getvalue()
        self.assertIn('ausencias_primera_segunda_ambas 24 24 24 directas_recuperadas_perdidas 0 0 24', text)
        self.assertIn('calidad vacio/U todas fiables 0 R_indefinida 0 medianas N/D', text)
        self.assertIn('comparaciones 1 con_primeras 0', text)
        self.assertNotIn('sesiones_comparables', text)
        self.assertNotIn('cuantizacion', text)


def data(name):
    """Inyecta solo los campos usados despues de la auditoria de los lectores."""
    order, inv = host.OUTPUTS[name], host.INVERSIONS[name]
    rows = [sample(int(m), int(i)) for m, i in zip(order, inv, strict=True)]
    return dict(order=order, sessions=rows, sha256='banco en memoria'), {}


@patch.object(wire, 'unpack', unpack)
class ReportTests(unittest.TestCase):
    """Los dobles de lectura no acceden a imagen, documentos ni dispositivos."""

    def test_control(self):
        """El control tecnico no produce votos, cruces ni seleccion."""
        block = data(host.CONTROL)
        with patch.object(reader, 'read_series', return_value=block) as read, \
                patch.object(reader, 'evaluate', side_effect=AssertionError), redirect_stdout(StringIO()) as output:
            self.assertTrue(q.report([host.CONTROL]))
        read.assert_called_once_with(Path(host.CONTROL))
        text = output.getvalue()
        self.assertIn('Control tecnico GAIN PASS sin dictamen de asociacion', text)
        self.assertIn('cobertura gaincheck/U reinicios 2/2 parejas 48', text)
        for label in ('R_reinicio', 'Asociacion principal', 'cruces_dependientes', 'indicador ', 'mitades '):
            self.assertNotIn(label, text)
        block[1][0] = 'calendario'
        with patch.object(reader, 'read_series', return_value=block), redirect_stdout(StringIO()) as output:
            self.assertFalse(q.report([host.CONTROL]))
        self.assertIn('Control tecnico GAIN FAIL', output.getvalue())

    def study(self, blocks, selection, integrity=True):
        """El codigo de salida del diagnostico corresponde a integridad, nunca a seleccion."""
        with patch.object(reader, 'evaluate', return_value=(blocks, selection)) as evaluate, \
                patch.object(reader, 'read_series', side_effect=AssertionError), \
                redirect_stdout(StringIO()) as output:
            self.assertEqual(q.report(host.SERIES), integrity)
        evaluate.assert_called_once_with(Path(host.SERIES[1]))
        return output.getvalue()

    def test_independence(self):
        """Un resultado inverso en W no modifica la lectura de U ni usa el veredicto externo."""
        blocks = tuple(map(data, host.SERIES))
        text = self.study(blocks, False)
        self.assertIn('Asociacion principal R primeras U PASS', text)
        self.assertIn('indicador ambos/U R cruces 576/576 576/0/0 reinicios 8/8 media_disponible 1', text)
        self.assertIn('indicador ambos/W R cruces 576/576 0/0/576 reinicios 8/8 media_disponible 0', text)
        self.assertIn('cobertura ambos/U reinicios 8/8 parejas 192 sin_verificar 0', text)
        self.assertIn('contraste gain_b/M3/U mixtos 4/4', text)
        for doc, _ in blocks:
            for row in doc['sessions']:
                for i, g in enumerate(unpack(row)):
                    if not g.weighted:
                        unpack(row)[i] = g._replace(r=1.)
        self.assertIn('Asociacion principal R primeras U FAIL', self.study(blocks, True))

    def test_undefined(self):
        """Solo las primeras U fiables con R indefinida vetan el dictamen principal."""
        for index in (0, 1, 2):
            blocks = tuple(map(data, host.SERIES))
            observations = unpack(blocks[0][0]['sessions'][0])
            x = observations[index]
            observations[index] = x._replace(flags=x.flags & ~wire.DEFINED, r=None)
            text = self.study(blocks, False)
            expected = q.MISSING if index == 0 else 'PASS'
            self.assertIn('Asociacion principal R primeras U ' + expected, text)
            if index == 0:
                self.assertIn('R_sin_contraste gain_a/S1/U R_indefinida', text)
                self.assertIn('indicador ambos/U R cruces 570/576 570/0/0 reinicios 7/8', text)
                self.assertIn('indicador ambos/U C cruces 576/576 0/576/0 reinicios 8/8', text)

    def test_veto(self):
        """No compacta los vetos ni acredita oportunidades de reinicios ausentes."""
        blocks = tuple(map(data, host.SERIES))
        blocks[0][1][0] = 'repeticion'
        blocks[0][0]['sessions'][0] = None
        text = self.study(blocks, False, False)
        self.assertIn('excluido gain_a/S1 repeticion sin_verificar_por_brazo 24', text)
        self.assertIn('cobertura ambos/U reinicios 7/8 parejas 168 sin_verificar 24', text)
        self.assertIn('Asociacion principal R primeras U N/D', text)
        for doc, invalid in blocks:
            doc['sessions'].clear()
            invalid.update(dict.fromkeys(range(4), 'sin iniciar'))
        text = self.study(blocks, False, False)
        self.assertIn('cobertura ambos/W reinicios 0/8 parejas 0 sin_verificar 192', text)
        self.assertIn('indicador ambos/U R cruces 0/0 0/0/0 reinicios 0/8 media_disponible N/D', text)
        self.assertIn('Asociacion principal R primeras U N/D', text)

    def test_paths(self):
        """No mezcla carpetas, control, duplicados ni el orden inverso."""
        a, b = host.SERIES
        for args in ([a], [b], [a, a], [b, a], [host.CONTROL, a], [a, 'otra/' + b]):
            with self.assertRaises(ValueError):
                q.report(args)


class Integration(unittest.TestCase):
    """Ensayo con bytes sinteticos y el lector real, incluida la reserva historica."""

    def test_in_memory(self):
        """Los empates de cuatro reinicios no cubren los otros cuatro sin contraste."""
        # El banco heredado importa serial. El modulo vacio impide abrir cualquier puerto.
        with patch.dict('sys.modules', serial=ModuleType('serial')):
            from gain_reader_test import documents, in_memory
            with in_memory(documents()), redirect_stdout(StringIO()) as output:
                self.assertTrue(q.report([host.CONTROL]))
                self.assertTrue(q.report(host.SERIES))
        text = output.getvalue()
        for arm in ('U', 'W'):
            self.assertIn(f'cobertura ambos/{arm} reinicios 8/8 parejas 192 sin_verificar 0 '
                          'ausencias_primera_segunda_ambas 48 0 0 directas_recuperadas_perdidas 72 96 24', text)
            self.assertIn(f'indicador ambos/{arm} R cruces 144/144 0/144/0 reinicios 4/8 '
                          'media_disponible 0.5 exacta 1/2 media_completa N/D', text)
        self.assertIn('Asociacion principal R primeras U N/D', text)


if __name__ == '__main__':
    unittest.main()
