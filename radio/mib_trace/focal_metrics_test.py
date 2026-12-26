# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pruebas de FOCAL con documentos y paquetes en memoria, sin mediciones de campo."""
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from fractions import Fraction
from io import StringIO
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

import focal_metrics as f
import focal_reader_test as bank
from focal_reader_test import A, B, CONTROL


def missing(index, name, cases):
    """Construye ausencias en ambas rutas con los acumulados independientes de la primaria."""
    grants = set(range(f.gate.SLOTS))-cases.keys()
    masks = {i: (mask, mask) for i, (mask, _) in cases.items()}
    row = bank.synthetic(index, name, grants=grants, masks=masks)
    counts = row['mask']
    for i, (mask, cfi) in cases.items():
        bank.set_measure(row, i, 'both', cfi=cfi, tie=False, margin=1)
        if not mask:
            continue
        choice = {1: 1, 2: 2, 4: 3}.get(mask, 4)
        counts['m0_0'] -= 1
        counts[f'm0_{mask}'] += 1
        counts['a00'] -= 1
        counts[f'a{choice}0'] += 1
        if choice != 4:
            row['batch']['pos'] += 1
            row['hyp']['inferred0'] -= 1
            row['hyp'][f'inferred{choice}'] += 1
    f.gate.validate(row, index, name)
    return row


def changed_quality(indices, *args, **kwargs):
    """Fija valores de B en las dos copias C1 del banco antes de construir los enlaces F1."""
    source = bank.tide.records

    def records(*args, **kwargs):
        lines = source(*args, **kwargs)
        end = lines.index(bank.tide.coast.END)
        start = end-f.coast_wire.COPIES
        packets = [line[3:].decode('ascii') for line in lines[start:end]]
        for i in indices:
            j, h = divmod(i-f.gate.CALIBRATION, 2)
            bank.tide.coast.edit({'coast': dict(packets=packets)}, j, 16+28*h, struct.pack('<3H', 855, 35, 120))
        lines[start:end] = [b'C1 '+s.encode('ascii') for s in packets]
        return lines

    with patch.object(bank.tide, 'records', side_effect=records):
        return bank.synthetic(*args, **kwargs)


class MetricTests(unittest.TestCase):
    """Los criterios de integridad y la pregunta sobre el CFI son independientes."""

    @classmethod
    def setUpClass(cls):
        cls.files = bank.documents()
        cls.hashes = bank.historical_hashes(cls.files)

    def audit(self, name, expected, updates=None):
        """Ejercita el CLI con el lector real sobre el historial de prueba congelado."""
        with bank.in_memory(self.files | (updates or {}), self.hashes), redirect_stdout(StringIO()) as out:
            status = f.main([name])
        self.assertEqual(status, expected, out.getvalue()[-500:])
        return out.getvalue()

    def replace(self, name, index, row):
        """Conserva todos los indices del plan al cambiar una fila del banco de pruebas."""
        data = self.files[name]
        sessions = data['sessions'].copy()
        sessions[index] = row
        return data | dict(sessions=sessions)

    def test_masks(self):
        """Un candidato multiple tampoco es unico cuando incluye el CFI elegido."""
        for cfi in (1, 2, 3):
            self.assertEqual(f.mask_class(0, cfi), 'vacia')
            for mask in (3, 5, 6, 7):
                self.assertEqual(f.mask_class(mask, cfi), 'multiple')
            for candidate, mask in enumerate((1, 2, 4), 1):
                expected = 'unica_coincidente' if candidate == cfi else 'unica_discrepante'
                self.assertEqual(f.mask_class(mask, cfi), expected)
        for args in ((8, 1), (-1, 2), (1, 0), (4, 4), (1, True), (False, 1)):
            with self.assertRaises(ValueError):
                f.mask_class(*args)

    def test_control_and_first_block(self):
        """Ninguno de los dos documentos parciales habilita una conclusion cientifica."""
        with patch.object(f.gate, 'evaluate', side_effect=AssertionError), \
                patch.object(f, 'verdict', side_effect=AssertionError):
            control = self.audit(CONTROL, 0)
            block = self.audit(A, 0)
        self.assertIn('Control tecnico FOCAL PASS', control)
        self.assertIn('Integridad FOCAL PASS 2/2', control)
        self.assertIn('F1 64/64', control)
        self.assertNotIn('focal_a', control)
        self.assertIn('Integridad FOCAL PASS 4/4', block)
        self.assertIn('F1 128/128', block)
        self.assertIn('B sigue previsto', block)
        self.assertNotIn('focalcheck', block)
        self.assertNotIn('focal_b', block)
        for text in (control, block):
            self.assertNotIn('Contraste ulterior', text)
            self.assertNotIn('Discordancia universal', text)
            self.assertNotIn('Magnitud', text)

    def test_joint_no_absences(self):
        """La integridad de todas las copias no basta para resolver la hipotesis."""
        with patch.object(f.gate, 'evaluate', wraps=f.gate.evaluate) as evaluate:
            text = self.audit(B, 0)
        evaluate.assert_called_once_with(Path(B))
        for token in ('Integridad FOCAL PASS 8/8', 'Y1 1664/1664 C1 768/768 F1 256/256',
                      'calendario Total verificadas 640/640', 'identidades Total verificadas 128/128',
                      'SF5 Total comparaciones ausencia lecturas posiciones reinicios 0 0 0',
                      'indeterminada sin ausencias', 'Contraste ulterior sin justificar',
                      'Total A reinicios comparables 8/8', 'acierto-agotamiento combinaciones 160 separacion 0.5',
                      'F1 focal_a/S1 comparaciones A phase 0', 'F1 focal_b/S2 comparaciones B phase 6',
                      'Sesiones B con_cuarto previstos 12 admitidos 12 empates 12 sin_cruce 0 comparables 0',
                      'PCFICH A acierto-ausencia base reinicios comparables admitidos previstos 0 8 8',
                      'Total B-A calendario 640/640', 'dT11 dL NA NA', '96/286', '9600000'):
            self.assertIn(token, text)
        self.assertNotIn('focalcheck', text)

    def test_absences_both_routes(self):
        """Dos rutas en la misma captura dan una posicion. Repetir PH en otro bloque si cuenta."""
        a = missing(0, A, {8: (4, 1), 10: (0, 1), 11: (7, 1), 12: (2, 2), 13: (4, 2)})
        b = missing(0, B, {13: (2, 1)})
        text = self.audit(B, 0, {A: self.replace(A, 0, a), B: self.replace(B, 0, b)})
        for token in ('SF5 Total comparaciones ausencia lecturas posiciones reinicios 10 5 2',
                      'SF5 Total comparaciones unica lecturas posiciones reinicios 6 3 2',
                      'SF5 Total comparaciones unica_coincidente lecturas posiciones reinicios 2 1 1',
                      'SF5 Total identidades unica_discrepante lecturas posiciones reinicios 2 1 1',
                      'refutada por coincidencia', 'Contraste ulterior justificado lecturas posiciones reinicios 4 2 2'):
            self.assertIn(token, text)
        for arm in ('A', 'B'):
            for key in f.MASKS:
                self.assertIn(f'F1 focal_a/S1 comparaciones {arm} {key} n 1', text)
            self.assertIn(f'F1 focal_a/S1 comparaciones {arm} ausencia n 4', text)

    def test_one_restart(self):
        """Dos controles, una identidad y cuatro lecturas no crean un segundo reinicio principal."""
        control = self.files[CONTROL] | dict(sessions=[missing(i, CONTROL, {10: (1, 2)}) for i in (0, 1)])
        a = self.replace(A, 0, missing(0, A, {10: (1, 2), 11: (1, 3), 12: (0, 1)}))
        b = self.replace(B, 1, missing(1, B, {8: (1, 2), 10: (3, 3)}))
        text = self.audit(B, 0, {CONTROL: control, A: a, B: b})
        self.assertIn('compatible solo con los casos observados', text)
        self.assertIn('Contraste ulterior sin justificar lecturas posiciones reinicios 4 2 1', text)
        self.assertIn('SF5 Total comparaciones ausencia lecturas posiciones reinicios 8 4 2', text)

    def test_without_unique_mask(self):
        """Una mascara vacia o ambigua deja indeterminada la pregunta del candidato unico."""
        row = missing(0, A, {10: (0, 1), 11: (5, 3)})
        text = self.audit(B, 0, {A: self.replace(A, 0, row)})
        self.assertIn('indeterminada sin candidato unico', text)
        self.assertIn('Contraste ulterior sin justificar', text)

    def test_signed_medians_and_logical_order(self):
        """Una ruta agotada tiene medida. Un margen redondeado a cero no fabrica empates."""
        row = bank.synthetic(locks={9: -7, 10: None, 11: None}, secondary={10: 0, 11: 0},
                             masks={10: (2, 1), 11: (2, 4)})
        bank.set_measure(row, 10, 'b', cfi=1, tie=True, merit=-35, margin=0)
        bank.set_measure(row, 11, 'b', cfi=2, tie=False, merit=12, margin=0)
        bank.set_measure(row, 12, 'both', merit=0, margin=0)
        bank.set_measure(row, 13, 'both', merit=-1, margin=4)
        text = self.audit(A, 0, {A: self.replace(A, 0, row)})
        self.assertIn('F1 focal_a/S1 comparaciones B merito negativo cero_redondeado positivo 2 1 77 '
                      'negativo con CFI distinto de 1 1', text)
        self.assertIn('F1 focal_a/S1 comparaciones A merito negativo cero_redondeado positivo 1 1 78 '
                      'negativo con CFI distinto de 1 1', text)
        self.assertIn('F1 focal_a/S1 comparaciones B ausencia n 2 medianas merito margen CFI -11.5 0 1.5 '
                      'CFI 1/2/3 1/1/0 empates 1', text)
        self.assertIn('F1 focal_a/S1 comparaciones A ausencia n 0 medianas merito margen CFI N/D N/D N/D', text)
        self.assertIn('F1 focal_a/S1 comparaciones B lock False ausencia n 2', text)
        for order in ('AB', 'BA'):
            self.assertIn(f'F1 focal_a/S1 comparaciones B order {order} ausencia n 1', text)
        self.assertIn('SF5 Total comparaciones unica_coincidente lecturas posiciones reinicios 1 1 1', text)
        self.assertIn('SF5 Total comparaciones unica_discrepante lecturas posiciones reinicios 1 1 1', text)

    def test_quality(self):
        """Solo el cambio con doble asignacion de igual geometria aporta diferencias."""
        grants = set(range(f.gate.SLOTS))-{12}
        row = changed_quality([10], grants=grants, accepted=grants, locks={9: -7, 10: None, 11: None, 12: None},
                              secondary={10: 9, 11: 9, 12: 1}, allocations={11: (0, 6, 1, 320)})
        f.gate.validate(row, 0, A)
        with redirect_stdout(StringIO()) as out:
            t = f.trial(A, 0, row, None, f.Counter())
        text = out.getvalue()
        self.assertIn('A sin agotamiento aciertos agotamientos ausentes 79 0 1 de 80', text)
        self.assertIn('B con agotamiento aciertos agotamientos ausentes 78 2 0 de 80', text)
        self.assertIn('F1 focal_a/S1 comparaciones B agotamiento n 2', text)
        self.assertIn('calidad focal_a/S1/cambios todas pares 1/3', text)
        self.assertIn('dT11 dL +0.030000 -0.002500', text)
        self.assertEqual(t.profiles['a'].combinations, 0)
        self.assertIsNone(t.profiles['a'].score['L'])
        self.assertEqual(t.profiles['b'].counts[0], 1)
        expected = dict.fromkeys(f.tide.FIELDS, Fraction(1, 2))
        expected.update(T11=0, D0=0, D1=0, L=0)
        self.assertEqual(t.profiles['b'].score, expected)
        self.assertEqual(t.session.readings[0].a['L'], Fraction(224*51+288*152, 512))
        # PH12 tiene asignacion en B sin RV ni asignacion en A.
        unpaired = t.session.slots[12-f.gate.CALIBRATION]
        self.assertEqual((unpaired.observation.a.rv, unpaired.observation.b.rv), (-1, 0))
        _, groups = f.assigned(t.session, 'b', True)
        self.assertEqual(sum(map(len, groups.values())), 80)
        self.assertEqual({key[0][5] for key in groups}, {0, 3})
        self.assertEqual({key[-1] for key in groups}, {0, 1, 2, 3})

    def test_control_contrast(self):
        """Cada estrato pesa igual. La deteccion puede retirar un estrato sin pareja."""
        def sample(i, parity, lock, status, merit, margin):
            measure = f.wire.Measurement(1, False, merit, margin)
            return f.Attempt('S1', i, 'a', False, 0, 'AB', parity, lock, status,
                             'vacia' if status == 'ausencia' else None, measure)

        rows = [sample(10, 0, False, 'ausencia', -1, 0), sample(26, 0, False, 'ausencia', 0, 1),
                sample(42, 0, False, 'acierto', 2, 3), sample(12, 1, True, 'ausencia', 2, 1),
                sample(28, 1, False, 'acierto', 7, 1), sample(44, 1, True, 'agotamiento', 100, 100)]
        rows += [rows[0]._replace(identity=True, i=8), rows[2]._replace(arm='b')]
        a, b = (f.control_contrast(rows, 'a', by_lock) for by_lock in (False, True))
        self.assertEqual(a, f.Matched((2, 2, 2), (3, 2), (3, 2), (Fraction(15, 4), Fraction(5, 4))))
        self.assertEqual(b, f.Matched((2, 2, 1), (3, 2), (2, 1), (Fraction(5, 2), Fraction(5, 2))))
        self.assertEqual(f.control_contrast(rows, 'b', False).delta, (None, None))
        with self.assertRaises(ValueError):
            f.control_contrast([*rows, rows[1]._replace(session='S2')], 'a', True)

    def test_pair_signs(self):
        """Se orienta por aciertos de cada ruta y se separan empates, modos y vetos."""
        changed = [i for i in range(8, 104) if not f.coast_wire.identity((i-8)//2)]
        locks = {8: -7, **dict.fromkeys(range(9, 104))}
        high = changed_quality(changed, 0, A, accepted=bank.ALL, locks=locks)
        f.gate.validate(high, 0, A)
        low = bank.synthetic(0, B, accepted=())
        other = bank.synthetic(1, A)
        sessions = [f.quality.analyze(f.base.SERIES[0], 0, high),
                    f.quality.analyze(f.base.SERIES[1], 0, low),
                    f.quality.analyze(f.base.SERIES[0], 1, other),
                    f.quality.analyze(f.base.SERIES[0], 2, bank.synthetic(2, A, accepted=())),
                    f.quality.analyze(f.base.SERIES[1], 2, None, 'sin iniciar')]
        for quarter in (False, True):
            for arm in ('a', 'b'):
                with redirect_stdout(StringIO()):
                    n = f.session_contrasts(sessions, arm, quarter)
                self.assertEqual([n[k] for k in ('previstos', 'admitidos', 'empates', 'comparables')],
                                 [6, 3, 1, 2])
                self.assertEqual([n[k] for k in ('mayor_T11', 'menor_L', 'ambos')], [2 if arm == 'b' else 0]*3)

    def test_veto(self):
        """Las ausencias en sesiones excluidas no votan. No se compacta un bloque truncado."""
        a = self.replace(A, 1, missing(1, A, {10: (1, 2)}))
        a['sessions'][1]['focal']['packets'].pop()
        b = self.files[B] | dict(sessions=self.files[B]['sessions'][:-1])
        with patch.object(f, 'verdict', side_effect=AssertionError), \
                patch.object(f.tide, 'verdict', side_effect=AssertionError):
            text = self.audit(B, 2, {A: a, B: b})
        for token in ('Integridad FOCAL FAIL 6/8', 'F1 192/256', 'Solo descriptivo',
                      'calendario Total verificadas 480/640 excluidas 80 sin verificar 80',
                      'identidades Total verificadas 96/128', 'focal_a/S2 A sin verificar NA',
                      'SF5 Total comparaciones ausencia lecturas posiciones reinicios 0 0 0'):
            self.assertIn(token, text)
        self.assertNotIn('Contraste ulterior', text)
        self.assertNotIn('F1 focal_a/S2 comparaciones', text)

    def test_blocking_control_and_invalid_inputs(self):
        """Un fallo F1 impide abrir ambos bloques. El CLI rechaza documentos ajenos o vacios."""
        control = deepcopy(self.files[CONTROL])
        bank.set_measure(control['sessions'][1], 10, 'both', cfi=1)
        text = self.audit(CONTROL, 2, {CONTROL: control})
        self.assertIn('Integridad FOCAL FAIL 1/2', text)
        for name in (A, B):
            self.assertIn('Auditoria FOCAL FAIL', self.audit(name, 2, {CONTROL: control}))
        self.assertIn('Auditoria FOCAL FAIL', self.audit('tide_a.json', 2))
        self.assertIn('Auditoria FOCAL FAIL', self.audit(A, 2, {A: b'{}'}))
        with redirect_stderr(StringIO()):
            self.assertEqual(f.main([]), 2)
        with patch.object(unittest.defaultTestLoader, 'loadTestsFromModule', return_value=unittest.TestSuite()):
            self.assertRaisesRegex(ValueError, 'sin pruebas', f.self_test)

    def test_diagnostic(self):
        """El motivo del rechazo no expone el texto de la linea ni una categoria ajena."""
        row = bank.replay(b'CHECK ok=1\nREADY\ntexto_privado\n', 1, CONTROL, catch=True)
        text = self.audit(CONTROL, 2, {CONTROL: self.replace(CONTROL, 1, row)})
        self.assertIn('Rechazo del lector imprimible', text)
        self.assertNotIn('texto_privado', text)
        row['diagnostic']['kind'] = 'texto_privado'
        text = self.audit(CONTROL, 2, {CONTROL: self.replace(CONTROL, 1, row)})
        self.assertIn('Diagnostico de rechazo no verificable', text)
        self.assertNotIn('texto_privado', text)


if __name__ == '__main__':
    unittest.main()
