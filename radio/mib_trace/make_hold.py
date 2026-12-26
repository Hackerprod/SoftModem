# SPDX-License-Identifier: AGPL-3.0-or-later
"""Stage continuous public SI reception with the frozen ANCHOR correction."""
from pathlib import Path
import sys

from make_anchor import anchor
from make_gap import once
from make_pairsib import paired_downlink
from quality_phy import transform


def hold(source):
    """Keep the eight calibration slots and apply B to the next 96 scheduled slots."""
    staged = once(anchor(source), 'PHASE_CAPACITY = 96', 'PHASE_CAPACITY = 104')
    staged = once(staged,
                  '/* Schedule by pair ordinal even when a capture or timing check fails. */',
                  '/* Keep the frozen correction across missing observations. */')
    return once(staged, '''    static const uint8_t abba[] = {0, 1, 1, 0};
    int pair = (i - ANCHOR_CAL) / 2;
    anchor_run->b[i] = abba[pair % 4] ^ join_inverse;
    anchor_run->hz[i] = anchor_run->b[i] ? anchor_run->delta : 0;''',
                '''    anchor_run->b[i] = 1;
    anchor_run->hz[i] = anchor_run->delta;''')


if __name__ == '__main__':
    src, dl, dst, dst_dl = (Path(arg).resolve() for arg in sys.argv[1:])
    if len({src, dl, dst, dst_dl}) != 4 or (src.name, dl.name) != ('dual.c', 'dual-dl.c'):
        raise ValueError('Expected dual.c, dual-dl.c and two distinct staged destinations')
    main_text = hold(src.read_text(encoding='utf8'))
    dl_text = transform(paired_downlink(dl.read_text(encoding='utf8')))
    dst.write_text(main_text, encoding='utf8')
    dst_dl.write_text(dl_text, encoding='utf8')
