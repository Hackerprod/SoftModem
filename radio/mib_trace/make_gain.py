# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera GAIN desde DUAL verificando las fuentes completas de ANGLE y GAIN."""
from itertools import combinations
from pathlib import Path
import sys

import make_angle
from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_gap import once
from make_solo import fragment


GAIN_SHA256 = '2383991c4cd931faec6e45f5467456d4ba0d138ca8bc36e88f2ebfeabcd5d62d'
GAIN_DL_SHA256 = 'e34475cd45630193148c123874c6ece70194c6cb2ae5ec462c0388ef4b9d2fd9'


def gain(text):
    """Conservar FOLLOW y JOIN y sustituir solamente el observador adicional."""
    app = make_angle.angle(text)
    checked(encoded(app), make_angle.ANGLE_SHA256, 'ANGLE app_main.c')
    app = once(app, fragment('angle_types.inc'), fragment('gain_types.inc'))
    start = app.index('static struct anchor_sweep {')
    stop = app.index('/* Un fallo de transporte nunca cambia', start)
    app = once(app, app[start:stop], fragment('gain_memory.inc') + '\n')
    # Conservar el prestamo y la copia compacta de los trece campos de calidad.
    start = app.index('/* Una observacion requiere las seis correlaciones')
    stop = app.index('enum { QUALITY_BYTES =', start)
    app = once(app, app[start:stop], '''/* La fila adicional se valida al informar junto con el estado de JOIN. */
static void angle_finish(int i, bool grant)
{
    struct quality_row *q = &anchor_run->work;
    if (grant && !q->nr) q->invalid = 1;
    if (!angle_save(&quality_rows[i], q, grant)) anchor_run->transport_error = 1;
    discard(q, sizeof *q);
}
''')
    plan = '        if (measure) late_slot->flags = late_assignment;'
    app = once(app, plan, plan + '''
        /* Planificar W por posicion antes de cualquier salida, sin usar el resultado. */
        if (measure) anchor_run->gains[i - ANCHOR_CAL].flags = gain_plan(i, join_inverse);''')
    app = once(app, fragment('angle_wire.inc'), fragment('gain_wire.inc'))
    return once(app, '    angle_report();', '    gain_report();')


def downlink(text):
    """Medir U y W sobre la misma tabla B y tomar una sola decision en cada asignacion."""
    dl = make_angle.downlink(text)
    checked(encoded(dl), make_angle.ANGLE_DL_SHA256, 'ANGLE dl_rar.c')
    dl = once(dl, fragment('angle_types.inc') + '\n' + fragment('angle_phy.inc'),
              fragment('gain_types.inc'))
    # Retirar las proyecciones AG1. La unica que se conserva se mide en s11.
    for marker, replacement in (
        ('    if (filtered && !quality_coherence(&later_b, t01_b))', ''),
        ('        row->n8 = updates;', ''),
        ('    row->t11a = ta;', '    if (!gain_projection(gain, &b, tb)) return false;\n'),
    ):
        end = dl.index(marker)
        start = dl.rindex('\n', 0, dl.rindex('struct angle_row *observer =', 0, end)) + 1
        dl = once(dl, dl[start:end], replacement)
    # Extraer la expresion comun para no invertir g ni depender del umbral.
    dl = once(dl, '''static inline bool smooth_gain(struct smooth_pair *p)
{
    float xr = crealf(p->x), xi = cimagf(p->x), yr = crealf(p->y), yi = cimagf(p->y);
    float power = xr * xr + xi * xi + yr * yr + yi * yi;''',
              '''static inline float gain_power(const struct smooth_pair *p)
{
    float xr = crealf(p->x), xi = cimagf(p->x), yr = crealf(p->y), yi = cimagf(p->y);
    return xr * xr + xi * xi + yr * yr + yi * yi;
}

static inline bool smooth_gain(struct smooth_pair *p)
{
    float power = gain_power(p);''')
    marker = '/* En once los canales y sus ganancias son de solo lectura.'
    dl = once(dl, marker, fragment('gain_phy.inc') + '\n' + marker)
    dl = once(dl, 'struct late_row *row, struct epoch_counts *counts, const cplxf *grid)',
              'struct late_row *row, struct epoch_counts *counts, const cplxf *grid,\n'
              '                         struct gain_row *gain)')
    dl = once(dl, 'span_predict(work, table, control, quality, late, counts, grid)',
              'span_predict(work, table, control, quality, late, counts, grid, gain)')
    selected = '    const bool choose_b = late && (late->flags & LATE_B);'
    dl = once(dl, selected, selected + '''
    struct gain_state gs = {0};
    struct gain_row *gain = late ? gain_current() : NULL;
    if (late) {
        if (!choose_b || !gain || (gain->flags & ~GAIN_PLAN)) return -EINVAL;
        if (gain->flags & GAIN_PLAN) gain->flags |= GAIN_APPLIED;
    }''')
    before = '        /* El seguimiento conserva el angulo medido con el canal original. */'
    dl = once(dl, before, '''        /* Usar la tabla vigente despues de cada renovacion y solo al iniciar la epoca. */
        if (gain && (l == cfi || l == 4 || l == 8) &&
            !gain_epoch(&gs, gain, table, quality, l, pair, kidx_in)) goto demap_done;
''' + before)
    decl = '            float bits_b[4], *active = bits;'
    dl = once(dl, decl, decl + '\n            float weight = 0.0f;')
    choose = '                    if (choose_b) active = bits_b;'
    dl = once(dl, choose, choose + '''
                    if (gain) {
                        weight = gain_power(&p->b) / gs.mean;
                        if (!quality_finite(weight) || weight < 0.0f) goto demap_done;
                        gs.seen++;
                        if (in_tail) gain_tail(&gs, gain, p->b.gain, weight, bits_b);
                    }''')
    start = dl.index('float llr = -active[bi] * s * 20.0f;')
    end = dl.index('\n', start)
    dl = once(dl, dl[start:end], dl[start:end] + '''
                if (gain) llr = gain_quant(gain, llr, weight, in_tail);''')
    done = '        late->d11b = db;\n    }'
    return once(dl, done, '''        late->d11b = db;
        if (!gain_complete(&gs, gain, gap, nprb, kidx_in)) return -EDOM;
    } else if (smt && !gain_calibration(gap->count[GAP_CLIPPED])) return -EDOM;''')


def stage(args):
    """Validar entradas, alias y ambas huellas antes de escribir los dos destinos."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para GAIN')
    app = gain(source(src, DUAL_SHA256))
    phy = downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), GAIN_SHA256, 'GAIN app_main.c')
    dl_bytes = checked(encoded(phy), GAIN_DL_SHA256, 'GAIN dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
