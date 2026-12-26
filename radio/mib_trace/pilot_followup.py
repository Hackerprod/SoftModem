# SPDX-License-Identifier: AGPL-3.0-or-later
"""Recount first-look quality contrasts in physical sessions with carrier tracking."""
from collections import Counter, defaultdict
import hashlib
import importlib
import pairsib_host
import json
from pathlib import Path
from quality_metrics import KEYS, auc, medians, require
from si_integrity import issues

RUNS = ('anchor', 'hold', 'follow', 'follow_repeat', 'tracked', 'power')

def report(stem):
    """Use one stratum per reset, treatment, phase, RV and resource geometry."""
    image = stem.partition('_repeat')[0]
    host = importlib.import_module(image + '_host')
    # The single-run collectors set global assignments for their own schedules.
    importlib.reload(pairsib_host)
    host.configure()
    data = json.loads(Path(stem + '.json').read_text())
    require(hashlib.sha256(Path(image + '.bin').read_bytes()).hexdigest() == data['sha256'].lower(), stem)
    require(host.ORDER == data['order'] and len(host.ORDER) == len(data['sessions']), 'reset count')
    totals = Counter(planned=len(host.ORDER))
    observations = [[], []]
    for index, session in enumerate(data['sessions']):
        if session.get('status') != 'complete':
            print(stem, index+1, 'incomplete')
            continue
        host.validate(session, index)
        require(not issues(session), 'control or trust discrepancy')
        groups = defaultdict(lambda: [[], []])
        for i in range(host.CALIBRATION, len(session['ph']), 2):
            p, j, q = [session[k][i] for k in ('ph', 'join', 'qual')]
            arm = session['pwr' if image == 'power' else 'anch'][i]['b']
            require(p['grant'] == j['trust'] and not j['used'], 'bad first look')
            if j['trust'] and not q['invalid']:
                key = (arm, p['phase'], p['rv'], q['rb'], q['nr'], q['k'], q['cfi'])
                groups[key][j['accepted']].append(q)
        strata, pairs, both, values = auc(groups)
        print(stem, index+1, 'strata', strata, 'pairs', pairs, 'AUC', *values)
        if not pairs:
            continue
        totals['matched'] += 1
        for target, rows in zip(observations, both):
            target.extend(rows)
        for k, v in zip(KEYS, values):
            totals[k] += int(v >= 0.6)
    for category, rows in zip(('miss', 'hit'), observations):
        totals[category] = len(rows)
        print(stem, category, len(rows), medians(rows))
    print('series', stem, dict(totals))
    return totals

if __name__ == '__main__':
    total = Counter()
    for file in RUNS:
        total.update(report(file))
    print('all', dict(total))
