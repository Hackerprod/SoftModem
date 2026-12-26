# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera SOLOARENA desde las dos entradas DUAL y las dos salidas verificadas de SOLO."""
from itertools import combinations
from pathlib import Path
import sys

from make_confirm import DUAL_DL_SHA256, DUAL_SHA256, checked, encoded, source
from make_gap import once
import make_solo
from make_solo import SOLO_DL_SHA256, SOLO_SHA256, fragment


SOLOARENA_SHA256 = '49e03a3b22ab0f03c2f8219a4324fe0b577d8fc699c373d0badfae838a8555e6'
SOLOARENA_DL_SHA256 = '5bffee681221f444f3bccff92a7e6fc81f4bd379a4154ecc99cb0c57d5923a4c'


def soloarena(text):
    """Cambiar solo la toma de la segunda lectura y su informe al final."""
    app = make_solo.solo(text)
    checked(encoded(app), SOLO_SHA256, 'SOLO app_main.c')
    app = once(app, fragment('solo_pair.inc'),
               fragment('soloarena_types.inc') + '\n' + fragment('soloarena_pair.inc'))
    return once(app, fragment('solo_wire.inc'), fragment('soloarena_wire.inc'))


def downlink(text):
    """Tomar el origen al reservar y mantener el turbo y la politica de SI."""
    dl = make_solo.downlink(text)
    checked(encoded(dl), SOLO_DL_SHA256, 'SOLO dl_rar.c')
    anchor = 'static int pdsch_decode(const uint32_t* words, int n, int start, int subframe, int rb_start,'
    dl = once(dl, anchor, fragment('soloarena_types.inc') + '\n' + anchor)
    dl = once(dl, '''\tsrsran_tdec_t *tdec = control && control->decoder ? control->decoder : pusch_arena_alloc(sizeof(*tdec));
\tif (borrowed) saved = pusch_arena_exchange(control->turbo_workspace);
\tif (gap) gap->turbo = true;
    unsigned *solo_iteration = NULL;
    if (gap && subframe == 5 && tdec) {
        extern unsigned *sib_pair_llr(int16_t *, int, int);
        solo_iteration = sib_pair_llr(demi, K, rv);
    }
''', fragment('soloarena_primary.inc'))
    return once(dl, fragment('solo_phy.inc'), fragment('soloarena_phy.inc'))


def stage(args):
    """Exigir rutas distintas y comprobar ambas fuentes antes de escribir."""
    paths = [Path(arg).resolve() for arg in args]
    existing = [path for path in paths if path.exists()]
    if (len(paths) != 4 or len(set(paths)) != 4 or
            (paths[0].name, paths[1].name) != ('dual.c', 'dual-dl.c') or
            any(a.samefile(b) for a, b in combinations(existing, 2))):
        raise ValueError('Se requieren dual.c, dual-dl.c y dos destinos distintos')
    src, dl, dst, dst_dl = paths
    for target in (dst, dst_dl):
        if not target.parent.is_dir() or (target.exists() and not target.is_file()):
            raise ValueError('Destino no disponible para SOLOARENA')
    app = soloarena(source(src, DUAL_SHA256))
    phy = downlink(source(dl, DUAL_DL_SHA256))
    app_bytes = checked(encoded(app), SOLOARENA_SHA256, 'SOLOARENA app_main.c')
    dl_bytes = checked(encoded(phy), SOLOARENA_DL_SHA256, 'SOLOARENA dl_rar.c')
    dst.write_bytes(app_bytes)
    dst_dl.write_bytes(dl_bytes)


if __name__ == '__main__':
    stage(sys.argv[1:])
