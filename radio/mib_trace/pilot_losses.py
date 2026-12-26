# SPDX-License-Identifier: AGPL-3.0-or-later
"""Localizar las perdidas por etapa sin imputar fallos de transporte a la radio."""
from collections import Counter
from pathlib import Path
import hashlib
import importlib
import json
import sys

from quality_metrics import require
from si_integrity import issues


def stage(row, i):
    """Separar la ausencia de asignacion de la ausencia de un CRC aceptable."""
    ph, join = row['ph'][i], row['join'][i]
    require(ph['grant'] == join['trust'] and not ph['veto'], 'unresolved control')
    if not ph['ok']:
        require(not ph['grant'] and not join['accepted'], 'unavailable observation')
        return 'no capture'
    if not ph['grant']:
        require(not ph['crc'] and not ph['uper'] and not join['accepted'], 'no grant')
        return 'no grant'
    if not ph['crc']:
        require(not ph['uper'] and not join['accepted'], 'no crc')
        return 'no crc'
    if not ph['uper']:
        require(not join['accepted'], 'unexpected parse')
        return 'no parse'
    require(join['accepted'], 'inconsistent strict acceptance')
    return 'strict'


def report(name):
    """Cada ensayo tiene su propio auditor. Excluir una sesion requiere dar su indice."""
    path = Path(name)
    host = importlib.import_module(path.stem + '_host')
    host.configure()
    data = json.loads(path.read_text(encoding='utf8'))
    require(data['sha256'].lower()==hashlib.sha256(path.with_suffix('.bin').read_bytes()).hexdigest(),
            'wrong image')
    require(data['order']==host.ORDER and len(data['sessions'])==len(host.ORDER),'missing reset')
    count = Counter()
    for ix, row in enumerate(data['sessions']):
        require(row['index']==ix+1, 'bad reset index')
        if row.get('status')!='complete':
            print(path.name, ix+1, 'incomplete',row.get('status'))
            count['incomplete'] += 1
            continue
        host.validate(row, ix)
        # Cualquier disparidad CRC/aceptacion se clasifica por fila aqui, sin
        # modificar el dictamen original ni ignorar conflictos de otros controles.
        findings = issues(row)
        if findings:
            print(path.name, ix+1, 'diagnostics', findings)
        require(all(v == 'CRC without strict acceptance' for v in findings), 'SI anomaly')
        current = Counter(stage(row,i) for i in range(len(row['ph'])))
        current['no opportunity'] = host.SLOTS-len(row['ph'])
        require(sum(current.values())==host.SLOTS,'slot count')
        count.update(current)
    print(path.name, dict(count))
    return count


if __name__=='__main__':
    total=Counter()
    for source in sys.argv[1:] or ['reuse.json','late.json','ports.json']:
        total.update(report(source))
    print('total',dict(total))
