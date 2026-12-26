# SPDX-License-Identifier: AGPL-3.0-or-later
"""Valida por separado los bancos de tonos y los criterios de lectura de SPAN."""
from contextlib import redirect_stdout
from pathlib import Path
import io
import sys

from quality_metrics import require
from span_metrics import compare_bank, inspect

PREVIOUS = {'scratchhold':'scratch', 'scratch':'scratchcheck'}


def pools(s, shadow):
    """Incluir la reserva y la liberacion en el coste de cada barrido completo."""
    valid = compare_bank(s, shadow)
    p, b = s['pool'], s['bank']
    n = b['n']
    setup = p['setup'] + p['close']
    observed = (p['calls']==p['ready']==1 and p['got']==p['freed']==3 and
                p['bytes']==2400 and not p['err'] and p['setup']>0 and p['close']>0)
    overhead = setup + sum(b[k] for k in ('save','load','wipe'))
    baseline = b['orig']
    ok = n>0 and valid and observed and (baseline>overhead if shadow else baseline==0)
    scale = n * s['grid']['mhz']
    avg = round(overhead / scale,4) if scale else None
    net = round((baseline-overhead) / scale,4) if scale and shadow else None
    print('pool',s['index'], 'got freed err', p['got'],p['freed'],p['err'],
          'setup close', p['setup'],p['close'], 'avg us', avg,'net us',net,'ok',ok)
    return ok


def audit(path):
    """No reutilizar los datos ni el dictamen de un intento de reserva distinto."""
    kind=path.stem
    require(kind in set(PREVIOUS)|{'scratchcheck'},'unknown trial')
    if kind in PREVIOUS:
        with redirect_stdout(io.StringIO()):
            passed=audit(path.with_name(PREVIOUS[kind]+'.json'))
        require(passed,'preceding trial failed')
    return inspect(path, kind, bank=pools)


if __name__=='__main__':
    sys.exit(0 if audit(Path(sys.argv[1])) else 2)
