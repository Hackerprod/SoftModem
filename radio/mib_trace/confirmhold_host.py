# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recoge CONFIRMHOLD y audita las 104 posiciones sin cambiar el plan de CONFIRM."""
from collections import Counter
from contextlib import contextmanager, redirect_stdout
import hashlib
from io import StringIO
from pathlib import Path
import sys
from unittest.mock import patch

from balance_host import ObservedSource
from balance_metrics import OBSERVER
import confirm_host as prior
import confirm_metrics
import fine_host
import follow_host
from margin_host import require
from pairsib_host import RV
import phase_host
from probe_host import PHASES
import scratchhold_host as base
from scratchhold_host import CALIBRATION, INVERSE, ORDER, SLOTS
from si_integrity import issues
from truth_metrics import check_masks

IMAGE = Path(__file__).with_name('confirmhold.bin')
SERIES = 'confirmhold.json'
MASK = ({'confirmed'} | {f'm{sf}_{value}' for sf in range(2) for value in range(16)}
        | {f'{key}{c}{g}' for key in 'ab' for c in range(5) for g in range(4)})
FINAL = 'CRC without strict acceptance'


class ConfirmHoldRecords(base.ScratchHoldRecords):
    """Mantiene las dos rondas de SCRATCHHOLD y observa rechazos sin guardar texto."""

    def __init__(self, cd, row):
        super().__init__(ObservedSource(cd, row), row)

    def records(self, stream, start):
        """El informe de continuidad omite los paquetes de signos de la seleccion."""
        for line in super().records(stream, start):
            require(not line.lstrip().startswith((b'TR1', b'BND')), 'informe ajeno a CONFIRMHOLD')
            yield line


@contextmanager
def configure(plan=base):
    """Restaura incluso tras un fallo los tres ajustes compartidos por ambos planes."""
    with patch.object(fine_host, 'ORDER', plan.ORDER), patch.object(fine_host, 'INVERSE', plan.INVERSE), \
            patch.object(phase_host, 'schedule', phase_host.schedule):
        plan.configure()
        require((ORDER, INVERSE, CALIBRATION, SLOTS, prior.SLOTS) == ('2323', '0000', 8, 104, 96)
                and (fine_host.ORDER, fine_host.INVERSE) == (plan.ORDER, plan.INVERSE)
                and all(phase_host.schedule(int(m)) == [int(m)-2] * plan.SLOTS for m in '23'),
                'calendario CONFIRMHOLD incompatible')
        yield


def selection(path):
    """Exige el control y la seleccion originales sin abrir SCRATCH ni mezclar calendarios."""
    with configure(prior), redirect_stdout(StringIO()):
        require(confirm_metrics.report(Path(path).with_name(prior.SERIES)), 'seleccion CONFIRM fallida')


def check_image(digest):
    """Compara la imagen solicitada o la huella archivada con el binario local."""
    require(type(digest) is str and digest.lower() == hashlib.sha256(IMAGE.read_bytes()).hexdigest(),
            'SHA256 de CONFIRMHOLD incorrecto')


def check_assignments(row):
    """Vincula cada suma a las dos fuentes de la misma pareja incluida la calibracion."""
    ph, joins, quality = (row[k] for k in ('ph', 'join', 'qual'))
    for i, (p, j) in enumerate(zip(ph, joins, strict=True)):
        phase = 2 * (row['mode'] - 2) + 4 * (i % 2)
        if j['trust']:
            require(p['phase'] == phase and p['rv'] == RV[phase], f'fase o RV no fiable en {i}')
        if j['used']:
            # HOLD ya verifica el paso y la ausencia de CRC en la primera lectura.
            require(i % 2 and joins[i-1]['trust'] and j['trust']
                    and quality[i-1]['k'] == quality[i]['k'], f'suma incompatible en {i}')


def check_counts(row):
    """Contrasta la tabla MASK con las decisiones de CFI y los totales independientes."""
    mask = row['mask']
    require(isinstance(mask, dict) and set(mask) == MASK, 'esquema MASK incorrecto')
    check_masks(row)
    counts = [mask[f'm0_{bit}'] for bit in (1, 2, 4)]
    positive = sum(counts)
    require(mask['confirmed'] <= row['mib']['confirmed'] and row['batch']['pos'] == positive
            and [row['hyp'][f'inferred{i}'] for i in range(4)] == [SLOTS-positive, *counts],
            'totales MASK BATCH HYP incompatibles')
    grants = Counter(q['cfi'] for q in row['qual'])
    require(all(row['full'][f'g{i}'] == grants[i] for i in range(4)), 'totales MASK FULL incompatibles')


def diagnostic(row, index):
    """Reproduce el transporte y permite estudiar por separado el veto de validacion final."""
    require(isinstance(row, dict) and row.get('status') == 'complete' and row.get('check') is True,
            'reinicio incompleto')
    obs = row.get('observer')
    require(isinstance(obs, dict) and set(obs) == set(OBSERVER)
            and all(type(v) is int and v == 0 for v in obs.values()), 'rechazo del observador')
    require(not {'truth', 'closure', 'boundary'}.intersection(row), 'informe ajeno a CONFIRMHOLD')
    for group in ('si', 'grid', 'dual', 'full', 'mib', 'hyp', 'batch', 'sched'):
        require(isinstance(row[group], dict) and all(type(v) is int for v in row[group].values()),
                'contadores invalidos en ' + group)
    with configure():
        stats = base.validate(row, index)
    require(stats['y1_packets'] == 2*SLOTS and not stats['y1_missing'] and not stats['y1_damaged'],
            'rondas Y1 incompletas')
    require(not stats['bank_failures'] and not stats['pool_failures'], 'fallo BANK o POOL')
    require(len(row['ph']) == row['si']['si_attempts'] == SLOTS
            and all(p['ok'] and p['work'] for p in row['ph']), 'barrido SI incompleto')
    errors = issues(row)
    require(not errors or errors == [FINAL], 'SI ' + ', '.join(errors))
    check_assignments(row)
    check_counts(row)
    probes = row['probe']
    require(Counter((p['sf'], p['phase']) for p in probes)
            == Counter((sf, phase) for sf in (0, 5) for phase in PHASES)
            and all(p['ok'] and not p['err'] and p['alt'] < 250000
                    and (not p['strong'] or (p['same'] and p['half'])) for p in probes), 'veto PROBE')
    counts = Counter({f"SF{r['sf']}": r['active'] for r in row['ruse']})
    require(counts == Counter(SF5=SLOTS, SF6=SLOTS), 'cobertura RUSE incompleta')
    counts.update(Y1=stats['y1_packets'], PROBE=len(probes), pares=stats['b_pairs'])
    return counts


def validate(row, index):
    """Mantiene todos los vetos independientes de la cadencia y de la continuidad."""
    counts = diagnostic(row, index)
    require(row['si']['si_crc'] == sum(j['accepted'] for j in row['join']), FINAL)
    return counts


def report(path):
    """El codigo de salida corresponde al conjunto completo de criterios."""
    from confirmhold_metrics import report as verdict
    return 0 if verdict(path) else 2


def main(args):
    """La seleccion y la identidad local se verifican antes de abrir el puerto."""
    if len(args) == 1:
        return report(args[0])
    if len(args) != 3:
        sys.exit('confirmhold_host.py PORT confirmhold.bin confirmhold.json | confirmhold_host.py confirmhold.json')
    path = Path(args[2])
    require(path.name == SERIES, 'salida esperada confirmhold.json')
    check_image(hashlib.sha256(Path(args[1]).read_bytes()).hexdigest())
    selection(path)
    # FOLLOW conserva cada reinicio y crea el archivo en modo exclusivo.
    # El informe veta los fallos finales sin perder los registros para el diagnostico.
    with configure():
        return follow_host.run(*args, ConfirmHoldRecords, diagnostic, report)


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))
