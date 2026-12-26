# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera ANGLE desde DUAL con las mediciones y la decision de CONFIRMHOLD."""
from itertools import combinations
from pathlib import Path
import sys

from make_confirm import DL_SHA256, DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_confirmhold import CONFIRMHOLD_SHA256, confirmhold
from make_gap import once
import make_scratch
from make_solo import fragment


ANGLE_SHA256 = '278f10a653da4665603227e5cce3692f312d3c9ba40d0aebcb4fd709ecbf17f0'
ANGLE_DL_SHA256 = '13ed87951edf26a05379dd7eecc49bc5ca7944ae56f5b0b34712a965d7a0337a'


def angle(text):
    """Conservar el calendario y prestar una sola fila de calidad al enlace descendente."""
    app = confirmhold(text)
    checked(encoded(app), CONFIRMHOLD_SHA256, 'CONFIRMHOLD app_main.c')
    app = once(app, 'static struct quality_row *quality_rows;\n', fragment('angle_types.inc'))
    start = app.index('static struct anchor_sweep {')
    stop = app.index('enum { QUALITY_BYTES =', start)
    app = once(app, app[start:stop], fragment('angle_memory.inc') + '\n')
    # Usar la misma pareja de enteros aun si se veta el transporte.
    for context in ('        if (!(anchor_run->valid_mask', '        int phase = 2 * (phase_mode'):
        app = once(app, '        const struct quality_row *q = &quality_rows[k];\n' + context,
                   '''        const struct angle_tracking f = angle_tracking_read(&quality_rows[k]);
        const struct angle_tracking *q = &f;
''' + context)
    app = once(app, '        quality_current = quality_rows ? &quality_rows[i] : NULL;',
               '        angle_begin();')
    app = once(app, '''            if (quality_rows) {
                struct quality_row *q = &quality_rows[i];
                if (!row->grant) *q = (struct quality_row){0};
                else if (!q->nr) q->invalid = 1;
            }''', '''            if (quality_rows) angle_finish(i, row->grant);''')
    app = once(app, '    const struct quality_row *q = &quality_rows[i];',
               '    const struct quality_saved *q = &quality_rows[i];')
    marker = '/* Solo al final del barrido. Mantener todos los indices aun ante fallos de salida. */'
    app = once(app, marker, fragment('angle_wire.inc') + '\n' + marker)
    report = 'static void span_report(void)\n{'
    return once(app, report, report + '\n    angle_report();')


def downlink(text):
    """Observar los seis acumuladores ya calculados sin tocar sus valores ni decisiones."""
    dl = make_scratch.downlink(text)
    checked(encoded(dl), DL_SHA256, 'CONFIRMHOLD dl_rar.c')
    marker = '/* Round after pooling all terms.'
    dl = once(dl, marker, fragment('angle_types.inc') + '\n' + fragment('angle_phy.inc') +
              '\n' + marker)
    for name, first, second, point in (
        ('01', 't01', 'later_b', '    if (filtered && !quality_coherence(&later_b, t01_b))'),
        ('23', 'prior', 'renewed', '        row->n8 = updates;'),
        ('11', 'a', 'b', '    row->t11a = ta;'),
    ):
        indent = point[:len(point) - len(point.lstrip())]
        guard = 'if (filtered) ' if name == '01' else ''
        observe = f'''{indent}struct angle_row *observer = angle_current();
{indent}if (observer) {{
{indent}    angle_observe(observer, AG_{name}A, &{first});
{indent}    {guard}angle_observe(observer, AG_{name}B, &{second});
{indent}}}
'''
        dl = once(dl, point, observe + point)
    return dl


def stage(args):
    """Rechazar alias y comprobar ambas fuentes completas antes de escribir."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para ANGLE')
    app = angle(source(src, DUAL_SHA256))
    phy = downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), ANGLE_SHA256, 'ANGLE app_main.c')
    dl_bytes = checked(encoded(phy), ANGLE_DL_SHA256, 'ANGLE dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
