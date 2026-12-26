# SPDX-License-Identifier: AGPL-3.0-or-later
"""Audita F1 PRISM y agrega por sesion C/D sin imputar lecturas ausentes."""
from collections import Counter, defaultdict
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import statistics
import sys
from unittest.mock import patch

import coast_wire
import focal_metrics as base
import prism_scope as gate
import prism_wire as wire
from margin_host import require
from truth_metrics import ERRORS

OUTCOMES = ('acierto', 'agotamiento', 'ausencia')
_BASE_VERDICT = base.verdict


def _values(path):
    """Reutiliza la admision historica y devuelve solo filas completas y verificadas."""
    path = Path(path)
    if path.name == gate.SERIES[1]:
        blocks, _ = gate.evaluate(path)
    else:
        blocks = (gate.read_series(path),)
    for name, (data, invalid) in zip((gate.SERIES if len(blocks) == 2 else (path.name,)), blocks, strict=True):
        for index, row in enumerate(data['sessions']):
            if index in invalid:
                continue
            observations = coast_wire.unpack(row)
            pairs = wire.unpack(row)
            require(len(observations) == len(pairs) == gate.SLOTS-gate.CALIBRATION,
                    'cantidad de lecturas PRISM incorrecta')
            yield f'{Path(name).stem}/S{index+1}', row, observations, pairs


def quality(path):
    """Agrupa C y D por reinicio, ruta, desenlace e identidad, conservando sentinelas."""
    for label, _row, observations, pairs in _values(path):
        flat = [value for pair in pairs for value in pair]
        c_missing = sum(value.c == 127 for value in flat)
        d_missing = sum(value.d == 127 for value in flat)
        print('PRISM calidad C/D', label, 'medidas', len(flat), '/ 192',
              'C127', c_missing, 'D127', d_missing,
              'calidad', 'COMPLETA' if len(flat) == 192 and not c_missing and not d_missing
              else 'INCOMPLETA')
        groups = defaultdict(list)
        for observation, pair in zip(observations, pairs, strict=True):
            for arm, value in zip(('a', 'b'), pair, strict=True):
                decision = getattr(observation, arm)
                outcome = 'acierto' if decision.accepted else 'agotamiento' if decision.grant else 'ausencia'
                cohort = 'identidad' if observation.identity else 'comparacion'
                groups[(arm, cohort, outcome)].append(value)
        for (arm, cohort, outcome), values in sorted(groups.items()):
            cfinite = [value.c for value in values if value.c != 127]
            dfinite = [value.d for value in values if value.d != 127]
            print('PRISM C/D', label, arm.upper(), cohort, outcome,
                  'n', len(values), 'C127', len(values)-len(cfinite),
                  'D127', len(values)-len(dfinite),
                  'C mediana', _fmt(statistics.median(cfinite) if cfinite else None),
                  'D mediana', _fmt(statistics.median(dfinite) if dfinite else None),
                  'C minimo-maximo', _range(cfinite), 'D minimo-maximo', _range(dfinite))


def _verdict(rows):
    """Aplica los requisitos PRISM de cobertura y medidas al dictamen de seleccion."""
    captured = StringIO()
    with redirect_stdout(captured):
        _BASE_VERDICT(rows)
    for line in captured.getvalue().splitlines():
        if not line.startswith('Contraste ulterior '):
            print(line)
    per_session = Counter(row.session for row in rows)
    complete = len(per_session) == 8 and all(count == 192 for count in per_session.values())
    finite = complete and all(row.measure.c != 127 and row.measure.d != 127 for row in rows)
    coincident = [row for row in rows if not row.identity and row.outcome == 'ausencia'
                  and row.absence == 'unica_coincidente']
    discordant = [row for row in rows if not row.identity and row.outcome == 'ausencia'
                  and row.absence == 'unica_discrepante']
    discordant_sessions = {row.session for row in discordant}
    eligible = finite and not coincident and len(discordant_sessions) >= 2
    print('PRISM cobertura C/D por reinicio', 'COMPLETA' if complete else 'INCOMPLETA',
          f'{sum(per_session.values())}/1536', 'reinicios', len(per_session), '/ 8',
          'medidas finitas', 'SI' if finite else 'NO',
          'unicas coincidentes', len(coincident),
          'unicas discrepantes', len(discordant), 'reinicios discrepantes', len(discordant_sessions))
    print('Contraste posterior de seleccion PRISM', 'justificado' if eligible else 'no justificado')


def _fmt(value):
    """Muestra los codigos normalizados por 126 o N/D para sentinelas."""
    return 'N/D' if value is None else f'{value / 126:.4f}'


def _range(values):
    """No convierte sentinelas de energia cero en medidas finitas."""
    return 'N/D' if not values else f'{min(values) / 126:.4f}..{max(values) / 126:.4f}'


def diagnostic_report(path):
    """Publica primero la clase C1 de calibracion cuando F1 o Y1 no existen."""
    path = Path(path)
    blocks = gate.evaluate(path)[0] if path.name == gate.SERIES[1] else (gate.read_series(path),)
    names = gate.SERIES if len(blocks) == 2 else (path.name,)
    for name, (data, invalid) in zip(names, blocks, strict=True):
        for index, reason in sorted(invalid.items()):
            if index >= len(data['sessions']):
                continue
            row = data['sessions'][index]
            try:
                values = gate.diagnostics(row)
            except (ValueError, KeyError, TypeError):
                print('PRISM diagnostico C1', f'{Path(name).stem}/S{index+1}',
                      'N/D', 'C1 o cierre incompleto', reason)
                continue
            failures = [(ph, code) for _, ph, code, status in values
                        if 1 <= code <= 9 and status == 10]
            if failures:
                ph, code = min(failures)
                gate.check_failed_diagnostic(row, ph)
                f1 = len(row.get('focal', {}).get('packets', []))
                y1 = len(row.get('transport', {}).get('packets', []))
                print('PRISM diagnostico C1', f'{Path(name).stem}/S{index+1}',
                      f'PH{ph}', 'clase', code, 'TWIN_FAULT', 10,
                      'rondas concordantes 2/2', 'C1 err', row['coast']['err'],
                      'F1 guardados', f1, 'Y1 guardados', y1,
                      'enlace Y1 no verificable sin Y1')
            elif row.get('coast', {}).get('err', 0):
                print('PRISM diagnostico C1', f'{Path(name).stem}/S{index+1}',
                      'sin clase PH de calibracion concordante', reason)


def report(path):
    """Mantiene los contrastes FOCAL y publica el nuevo diagnostico C/D por sesion."""
    try:
        diagnostic_report(path)
        def display(*args, **kwargs):
            """Cambia solo el nombre de la auditoria en etiquetas heredadas."""
            values = tuple(value.replace('FOCAL', 'PRISM') if type(value) is str else value
                           for value in args)
            print(*values, **kwargs)

        with patch.object(base, 'gate', gate), patch.object(base, 'wire', wire), \
                patch.object(base, 'verdict', _verdict), \
                patch.object(base, 'print', display, create=True):
            intact = base.report(path)
        quality(path)
        return intact
    except (OSError, RecursionError, *ERRORS):
        print('Auditoria PRISM FAIL. Registro, imagen o antecedentes no verificables.')
        return False


def self_test():
    """Ejecuta las pruebas de contrato nuevas y heredadas en el banco local."""
    import unittest
    import prism_reader_test
    import prism_metrics_test
    suite = unittest.TestSuite()
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(prism_reader_test))
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(prism_metrics_test))
    require(suite.countTestCases() > 0, 'sin pruebas PRISM')
    return unittest.TextTestRunner().run(suite).wasSuccessful()


def main(args):
    """La auditoria devuelve cero solo con todas las sesiones exigidas admitidas."""
    if len(args) != 1:
        print('--self-test | ' + ' | '.join((gate.CONTROL, *gate.SERIES)), file=sys.stderr)
        return 2
    try:
        return 0 if (self_test() if args[0] == '--self-test' else report(args[0])) else 2
    except (OSError, RecursionError, *ERRORS):
        print('Auditoria PRISM FAIL. Registro, imagen o antecedentes no verificables.')
        return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
